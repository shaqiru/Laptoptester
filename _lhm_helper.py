
import os
import json
try:
    import clr_loader
    import pythonnet
    rt = clr_loader.get_netfx()
    pythonnet.set_runtime(rt)
    import clr
    
    dll_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), '_lhm_lib', 'LibreHardwareMonitorLib.dll')
    if not os.path.exists(dll_path):
        dll_path = os.path.join(os.getcwd(), '_lhm_lib', 'LibreHardwareMonitorLib.dll')
    
    clr.AddReference(dll_path)
    from LibreHardwareMonitor.Hardware import Computer
    
    computer = Computer()
    computer.IsCpuEnabled = True
    computer.IsGpuEnabled = True
    computer.Open()
    
    result = {}
    for hw in computer.Hardware:
        hw.Update()
        hw_type = str(hw.HardwareType)
        for sensor in hw.Sensors:
            s_type = str(sensor.SensorType)
            val = float(sensor.Value) if sensor.Value is not None else 0.0
            if s_type == 'Temperature' and val > 0:
                key = f'{hw.Name}_{sensor.Name}'
                result[key] = val
    
    computer.Close()
    print(json.dumps(result))
except Exception as e:  # noqa: BLE001 - skrip pembantu: apa pun galatnya dilaporkan sebagai JSON ke pemanggil
    print(json.dumps({'error': str(e)}))
