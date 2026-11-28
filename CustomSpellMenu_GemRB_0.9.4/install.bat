@echo off
rem Copy any WeiDU binary from the game directory and run it with this tp2.
if not exist setup-customspellmenu.exe copy /Y setup-gui.exe setup-customspellmenu.exe >nul
setup-customspellmenu.exe --noautoupdate
