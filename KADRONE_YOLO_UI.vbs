Set WshShell = CreateObject("WScript.Shell")
WshShell.CurrentDirectory = "C:\kadrone_yolo"
WshShell.Run """C:\kadrone_yolo\venv\Scripts\pythonw.exe"" ""C:\kadrone_yolo\yolo_trainer_ui.py""", 1, False
