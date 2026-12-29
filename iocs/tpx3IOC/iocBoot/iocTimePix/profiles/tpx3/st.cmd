#!../../bin/linux-x86_64/tpx3App

< envPaths

< profiles/tpx3/unique.cmd
< common/st_core.cmd

< $(ADCORE)/iocBoot/commonPlugins.cmd
< profiles/tpx3/autosave.cmd

set_requestfile_path("$(ADTIMEPIX)/tpx3App/Db")

iocInit()

# Native NDStats profiles and axes (ADCore PR #616), after autosave restore.
# Keep plugin setup independent of detector hardware initialization.
dbpf("$(PREFIX)Stats1:ComputeStatistics", "1")
dbpf("$(PREFIX)Stats1:ComputeCentroid", "1")
dbpf("$(PREFIX)Stats1:ComputeProfiles", "1")
dbpf("$(PREFIX)Stats1:EnableCallbacks", "1")

# Detector init: profiles/tpx3/init/detector.cmd (paths + hw + RefreshConnection).
< profiles/tpx3/init/detector.cmd

# Basename only: save_restore derives .sav name from req path (must stay under ./autosave/tpx3/).
set_requestfile_path("profiles/tpx3")
create_monitor_set("auto_settings.req", 30, "P=$(PREFIX)")
