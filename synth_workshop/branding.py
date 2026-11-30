"""MES window identity. Native calls occur only when explicitly requested."""
import ctypes as ct
import os
from pathlib import Path


APP_USER_MODEL_ID = 'MossEngineSynth.Desktop'
ART_DIRECTORY = Path(__file__).resolve().parents[1] / 'art'
ICON_ICO = ART_DIRECTORY / 'moss-engine.ico'
ICON_PNG = ART_DIRECTORY / 'moss-engine.png'


def set_app_user_model_id():
    """Call before creating Tk, so Windows groups MES separately from Python.

    A missing shell API does not prevent the app from starting. This only sets
    the current process identity; it changes no global Windows preferences.
    """
    if os.name != 'nt':
        return False
    try:
        shell = ct.WinDLL('shell32.dll')
        function = shell.SetCurrentProcessExplicitAppUserModelID
        function.argtypes = [ct.c_wchar_p]
        function.restype = ct.c_int32
        return function(APP_USER_MODEL_ID) >= 0
    except (AttributeError, OSError):
        return False


def apply_window_icon(root):
    """Brand an existing Tk window; never create a root or open another window."""
    import tkinter as tk
    applied = False
    if os.name == 'nt' and ICON_ICO.is_file():
        try:
            root.iconbitmap(default=str(ICON_ICO))
            applied = True
        except (tk.TclError, OSError):
            pass
    if ICON_PNG.is_file():
        try:
            photo = tk.PhotoImage(master=root, file=str(ICON_PNG))
            root.iconphoto(True, photo)
            # Tk keeps a Tcl name, not a Python reference to the PhotoImage.
            root._mes_icon_photo = photo
            applied = True
        except (tk.TclError, OSError):
            pass
    return applied
