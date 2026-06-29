import win32file
import os
import threading
import time

class Scanner:
    def __init__(self):
        self._stop_event = threading.Event()
        self.signatures = {
            "jpg": {
                "header": b"\xFF\xD8\xFF",
                "footer": b"\xFF\xD9",
                "max_size": 10 * 1024 * 1024 # 10 MB limit
            },
            "png": {
                "header": b"\x89\x50\x4E\x47\x0D\x0A\x1A\x0A",
                "footer": b"\x49\x45\x4E\x44\xAE\x42\x60\x82",
                "max_size": 10 * 1024 * 1024
            },
            "pdf": {
                "header": b"\x25\x50\x44\x46",
                "footer": b"\x25\x25\x45\x4F\x46", # %%EOF
                "max_size": 20 * 1024 * 1024
            }
        }
        self.recovered_files = []

    def scan_drive(self, drive_handle, start_sector=0, num_sectors=1000000, sector_size=512, callback=None):
        """
        Scans the drive by reading sectors and checking for signatures.
        """
        self._stop_event.clear()
        self.recovered_files = []
        
        current_sector = start_sector
        
        # Buffer size: Read in chunks (e.g., 1MB) for efficiency
        chunk_size = 1024 * 1024 
        sectors_per_chunk = chunk_size // sector_size
        
        last_callback_time = 0
        
        try:
            # Seek to start
            win32file.SetFilePointer(drive_handle, start_sector * sector_size, win32file.FILE_BEGIN)
            
            while not self._stop_event.is_set():
                # Read chunk
                hr, data = win32file.ReadFile(drive_handle, chunk_size)
                if not data:
                    break

                # Simple signature search in this chunk
                for ext, sig_info in self.signatures.items():
                    header = sig_info["header"]
                    offset = 0
                    while True:
                        index = data.find(header, offset)
                        if index == -1:
                            break
                        
                        # Found a signature
                        # Calculate absolute sector
                        abs_sector = current_sector + (index // sector_size)
                        
                        file_info = {
                            "type": ext,
                            "sector": abs_sector,
                            "offset_byte": (current_sector * sector_size) + index, # Absolute byte offset
                            "size_limit": sig_info["max_size"],
                            "footer": sig_info["footer"]
                        }
                        self.recovered_files.append(file_info)
                        if callback:
                            callback("found", file_info)
                        
                        offset = index + 1
                
                current_sector += sectors_per_chunk
                
                # Throttle progress updates to 5 times per second
                if callback:
                    if time.time() - last_callback_time > 0.2:
                        callback("progress", current_sector)
                        last_callback_time = time.time()
                
                # Check bounds
                if num_sectors and (current_sector - start_sector) >= num_sectors:
                    break

        except Exception as e:
            if callback:
                callback("error", str(e))
        
        if callback:
            callback("done", len(self.recovered_files))

    def recover_file(self, drive_handle, file_info, output_path):
        """
        Reads raw data starting from file_info['offset_byte'] until footer or max size.
        """
        try:
            start_offset = file_info['offset_byte']
            max_size = file_info['size_limit']
            footer = file_info['footer']

            win32file.SetFilePointer(drive_handle, start_offset, win32file.FILE_BEGIN)
            
            # Read in chunks until footer found or max size reached
            buffer = b""
            bytes_read = 0
            chunk_read_size = 64 * 1024 # 64KB chunks

            while bytes_read < max_size:
                hr, data = win32file.ReadFile(drive_handle, chunk_read_size)
                if not data:
                    break
                
                buffer += data
                bytes_read += len(data)

                # Check for footer
                footer_index = buffer.find(footer)
                if footer_index != -1:
                    # Cut off after footer
                    buffer = buffer[:footer_index + len(footer)]
                    break
            
            # Write to output
            with open(output_path, "wb") as f:
                f.write(buffer)
            
            return True, f"Saved to {output_path}"

        except Exception as e:
            return False, str(e)

    def stop(self):
        self._stop_event.set()
