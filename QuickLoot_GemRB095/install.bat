@echo off
rem Copy any WeiDU binary from the game directory and run it with this tp2.
if not exist setup-quickloot.exe copy /Y setup-gui.exe setup-quickloot.exe >nul
setup-quickloot.exe --noautoupdate
