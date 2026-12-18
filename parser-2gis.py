#!/usr/bin/env python3
import multiprocessing
import runpy
import sys

if __name__ == '__main__':
    multiprocessing.freeze_support()  # PyInstaller child processes (GUI/multiprocessing)
    # Frozen PyInstaller builds are used as sys.executable by camoucore's GPU probe subprocess:
    # it runs `python -m camoucore.camoucat.host_rendering`, so forward that to the bundled module.
    if len(sys.argv) >= 3 and sys.argv[1] == '-m' and sys.argv[2].startswith(('camoucore.', 'camoucat.')):
        runpy.run_module(sys.argv[2], run_name='__main__', alter_sys=True)
    else:
        from parser_2gis import main

        main()
