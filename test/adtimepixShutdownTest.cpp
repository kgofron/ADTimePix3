/* Lifecycle test: ADTimePix vs. the ADCore NDArray shutdown contract
 * (areaDetector/ADCore PR #619). Hardware-free: the driver is created with
 * an empty server URL, so no Serval or detector connection is attempted.
 *
 * Contract points checked after the driver's shutdownPortDriver():
 *   - the base asynNDArrayDriver::shutdownPortDriver() ran (allocations
 *     stopped, cached pArrays[] released);
 *   - an NDArray retained by an outside owner (e.g. PVA) can be released after
 *     the driver is deleted;
 *   - shutdown and destruction are idempotent.
 * A control driver that does call the base shutdown validates the checks. */
#include <epicsUnitTest.h>
#include <testMain.h>
#include <epicsThread.h>
#include <epicsExit.h>
#include <asynPortDriver.h>
#include <ADDriver.h>
#include "ADTimePix.h"
#include <atomic>
#include <chrono>
#include <future>
#include <thread>
#include <type_traits>

// Test-only access to install a controlled joinable monitor. The monitor uses
// the real fault-stop code; gates model time spent before a fault or after
// cleanup while the callback still owns its stack and may publish state.
class ADTimePixShutdownTestPeer {
public:
    struct Monitor {
        ADTimePix* driver;
        bool faultFirst;
        std::promise<void> installed;
        std::promise<void> paused;
        std::promise<void> release;
        std::atomic<bool> finished{false};
        epicsThreadId handle = nullptr;
    };

    static void run(void* raw) {
        Monitor& monitor = *static_cast<Monitor*>(raw);
        monitor.installed.get_future().wait();
        if (monitor.faultFirst)
            (void)monitor.driver->stopAcquisition(true, "Injected monitor fault");
        monitor.paused.set_value();
        monitor.release.get_future().wait();
        if (!monitor.faultFirst)
            (void)monitor.driver->stopAcquisition(true, "Injected concurrent fault");
        // This flag models the callback's last action after stopAcquisition.
        monitor.finished.store(true);
    }

    static bool start(Monitor& monitor) {
        auto& driver = *monitor.driver;
        if (!driver.acquisitionCoordinator_.beginStart() ||
            !driver.acquisitionCoordinator_.noteResource(
                ADTimePix3Acquisition::Resource::MonitorThread)) return false;
        epicsThreadOpts options = EPICS_THREAD_OPTS_INIT;
        options.joinable = 1;
        std::lock_guard<std::mutex> guard(driver.callbackJoinMutex_);
        driver.callbackThreadId.store(epicsThreadCreateOpt(
            "shutdownTestMonitor", run, &monitor, &options));
        monitor.handle = driver.callbackThreadId.load();
        if (!monitor.handle) return false;
        monitor.installed.set_value();
        return true;
    }
};

namespace {

class ControlDriver : public ADDriver {
public:
    explicit ControlDriver(const char *port)
        : ADDriver(port, 2, 0, 0, 0, 0, 0, ASYN_DESTRUCTIBLE | ASYN_CANBLOCK, 1, 0, 0) {}
    virtual void shutdownPortDriver() { ADDriver::shutdownPortDriver(); }
};

size_t dims1[1] = {64};

/* The pool shutdown API is new in ADCore PR #619. Older ADCore bases do not
 * stop allocations, release cached arrays, keep the pool alive for retained
 * arrays, or tolerate a repeated base shutdown, so those checks are skipped. */
template <class T, class = void> struct HasPoolStop : std::false_type {};
template <class T>
struct HasPoolStop<T, std::void_t<decltype(&T::stopAllocations)> > : std::true_type {};
constexpr bool kBaseHasPr619 = HasPoolStop<NDArrayPool>::value;

/* pArrays is protected; the pointer-to-member of a derived class reaches it. */
struct Open : ADDriver {
    Open() : ADDriver("x", 1, 0, 0, 0, 0, 0, 0, 0, 0, 0) {}
    static NDArray *&cached(ADDriver *d, int i) {
        NDArray **asynNDArrayDriver::*pm = &Open::pArrays;
        return (d->*pm)[i];
    }
};

void checkContract(const char *label, ADDriver *drv, void (*doShutdown)(ADDriver *), bool repeatSafe)
{
    testDiag("--- %s ---", label);
    NDArray *retained = drv->pNDArrayPool->alloc(1, dims1, NDUInt8, 0, NULL);
    testOk(retained != NULL, "%s: alloc before shutdown", label);
    Open::cached(drv, 0) = drv->pNDArrayPool->alloc(1, dims1, NDUInt8, 0, NULL);
    testOk(Open::cached(drv, 0) != NULL, "%s: cached pArrays[0] allocated", label);

    doShutdown(drv);

    NDArray *late = drv->pNDArrayPool->alloc(1, dims1, NDUInt8, 0, NULL);
    if (kBaseHasPr619) {
        testOk(late == NULL, "%s: pool rejects allocations after shutdown", label);
        testOk(Open::cached(drv, 0) == NULL, "%s: cached pArrays[0] released by shutdown", label);
    } else {
        testSkip(2, "ADCore without PR #619: no pool shutdown contract");
    }
    if (late) late->release();

    if (repeatSafe) {
        doShutdown(drv); /* idempotent */
        testPass("%s: second shutdown returned", label);
    } else {
        testSkip(1, "ADCore base shutdown is not repeat-safe before PR #619");
    }

    if (!kBaseHasPr619) {
        // Older bases cannot support a release after driver deletion. Return
        // the test's arrays and drain their free-list storage while the pool
        // still exists, rather than leaking the allocations behind skipped checks.
        if (retained) retained->release();
        if (Open::cached(drv, 0)) {
            Open::cached(drv, 0)->release();
            Open::cached(drv, 0) = NULL;
        }
        drv->pNDArrayPool->emptyFreeList();
    }

    delete drv;
    testPass("%s: delete after shutdown returned", label);
    /* Pool must outlive the driver while an outside owner holds an array. */
    if (kBaseHasPr619) {
        testOk(retained->release() == ND_SUCCESS, "%s: late release of retained array", label);
    } else {
        testSkip(1, "older ADCore deletes the pool with the driver");
    }
}

void checkMonitorJoin(const char* port, bool faultFirst, bool directDelete)
{
    using namespace std::chrono_literals;
    ADTimePix* driver = new ADTimePix(port, "", 0, 0, 0, 0,
                                     ASYN_DESTRUCTIBLE, "/", "127.0.0.1");
    ADTimePixShutdownTestPeer::Monitor monitor{driver, faultFirst};
    auto paused = monitor.paused.get_future();
    if (!ADTimePixShutdownTestPeer::start(monitor) ||
        paused.wait_for(2s) != std::future_status::ready)
        testAbort("controlled monitor did not reach its gate");

    std::promise<void> teardownEntered;
    auto entered = teardownEntered.get_future();
    std::promise<void> teardownReturned;
    auto returned = teardownReturned.get_future();
    std::atomic<bool> joinedBeforeReturn{false};
    std::thread teardown([&]() {
        teardownEntered.set_value();
        if (directDelete) delete driver;
        else driver->shutdownPortDriver();
        joinedBeforeReturn.store(monitor.finished.load());
        teardownReturned.set_value();
    });
    entered.wait();
    testOk(returned.wait_for(100ms) == std::future_status::timeout,
           "%s: %s waits for monitor %s fault cleanup", port,
           directDelete ? "direct delete" : "shutdown",
           faultFirst ? "after" : "before");
    monitor.release.set_value();
    if (returned.wait_for(5s) != std::future_status::ready)
        testAbort("teardown did not finish after monitor release");
    teardown.join();
    testOk(joinedBeforeReturn.load(),
           "%s: teardown returned only after the monitor's final action", port);
    // Reap the test thread even when testing a broken driver that skipped it.
    if (!joinedBeforeReturn.load()) epicsThreadMustJoin(monitor.handle);
    if (!directDelete) {
        driver->shutdownPortDriver();
        delete driver;
    }
}

void shutdownVirtual(ADDriver *d) { d->shutdownPortDriver(); }

} // namespace

MAIN(adtimepixShutdownTest)
{
    testPlan(22);
    checkContract("control (ADDriver subclass)", new ControlDriver("shutCtl"), shutdownVirtual, kBaseHasPr619);
    checkContract("ADTimePix", new ADTimePix("shutTpx", "", 0, 0, 0, 0, ASYN_DESTRUCTIBLE,
                                             "/", "127.0.0.1"), shutdownVirtual, true);
    checkMonitorJoin("raceFaultShutdown", true, false);
    checkMonitorJoin("raceFaultDelete", true, true);
    checkMonitorJoin("raceStopShutdown", false, false);
    checkMonitorJoin("raceStopDelete", false, true);
    return testDone();
}
