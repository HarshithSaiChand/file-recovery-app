import wmi
import win32file
import contextlib

class DiskManager:
    def __init__(self):
        self.c = wmi.WMI()

    def get_drives(self):
        """
        Returns a list of physical drives.
        """
        drives = []
        try:
            # Win32_DiskDrive gives physical drives
            for drive in self.c.Win32_DiskDrive():
                # We want to identify if it's removable or fixed
                # MediaType: "External hard disk media", "Fixed hard disk media"
                # InterfaceType: "USB", "IDE", "SCSI"
                
                info = {
                    "device_id": drive.DeviceID, # e.g. \\.\PHYSICALDRIVE1
                    "model": drive.Model,
                    "size": int(drive.Size) if drive.Size else 0,
                    "interface": drive.InterfaceType,
                    "media_type": drive.MediaType,
                    "partitions": drive.Partitions
                }
                drives.append(info)
        except Exception as e:
            print(f"Error listing drives: {e}")
        return drives

    def get_drive_handle(self, physical_drive_path):
        """
        Opens a handle to the physical drive for reading.
        Requires Admin privileges.
        """
        try:
            handle = win32file.CreateFile(
                physical_drive_path,
                win32file.GENERIC_READ,
                win32file.FILE_SHARE_READ | win32file.FILE_SHARE_WRITE,
                None,
                win32file.OPEN_EXISTING,
                0,
                0
            )
            return handle
        except Exception as e:
            print(f"Failed to open drive {physical_drive_path}: {e}")
            return None
