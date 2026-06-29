import customtkinter as ctk
import threading
from backend.disk_manager import DiskManager
from backend.scanner import Scanner

ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("blue")

class FileRecoveryApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("RecoverX - Modern File Recovery")
        self.geometry("900x600")

        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self.disk_manager = DiskManager()
        self.scanner = Scanner()
        self.selected_drive = None
        self.scan_thread = None

        self._init_sidebar()
        self._init_main_area()

    def _init_sidebar(self):
        self.sidebar_frame = ctk.CTkFrame(self, width=200, corner_radius=0)
        self.sidebar_frame.grid(row=0, column=0, sticky="nsew")
        self.sidebar_frame.grid_rowconfigure(4, weight=1)

        self.logo_label = ctk.CTkLabel(self.sidebar_frame, text="RecoverX", font=ctk.CTkFont(size=20, weight="bold"))
        self.logo_label.grid(row=0, column=0, padx=20, pady=(20, 10))

        self.refresh_btn = ctk.CTkButton(self.sidebar_frame, text="Refresh Drives", command=self.refresh_drives)
        self.refresh_btn.grid(row=1, column=0, padx=20, pady=10)

        self.scan_btn = ctk.CTkButton(self.sidebar_frame, text="Start Scan", command=self.start_scan, state="disabled")
        self.scan_btn.grid(row=2, column=0, padx=20, pady=10)
        
        self.stop_btn = ctk.CTkButton(self.sidebar_frame, text="Stop Scan", command=self.stop_scan, state="disabled", fg_color="red", hover_color="darkred")
        self.stop_btn.grid(row=3, column=0, padx=20, pady=10)

    def _init_main_area(self):
        self.main_frame = ctk.CTkFrame(self, corner_radius=0, fg_color="transparent")
        self.main_frame.grid(row=0, column=1, sticky="nsew", padx=20, pady=20)
        self.main_frame.grid_rowconfigure(3, weight=1)
        self.main_frame.grid_columnconfigure(0, weight=1)

        # Header
        self.header_frame = ctk.CTkFrame(self.main_frame, fg_color="transparent")
        self.header_frame.grid(row=0, column=0, sticky="ew", pady=(0, 20))
        
        self.header_label = ctk.CTkLabel(self.header_frame, text="Select a Drive to Scan", font=ctk.CTkFont(size=18))
        self.header_label.pack(side="left")

        self.start_sector_entry = ctk.CTkEntry(self.header_frame, placeholder_text="Start Sector (0)")
        self.start_sector_entry.pack(side="right", padx=10)
        
        ctk.CTkLabel(self.header_frame, text="Start from:").pack(side="right") # Label next to entry

        # Drive Scrollable Frame
        self.drive_frame = ctk.CTkScrollableFrame(self.main_frame, label_text="Available Drives", height=150)
        self.drive_frame.grid(row=1, column=0, sticky="ew", pady=(0, 20))
        
        # Results Area (Improved)
        self.results_label = ctk.CTkLabel(self.main_frame, text="Scan Results", anchor="w")
        self.results_label.grid(row=2, column=0, sticky="w", pady=(0,5))

        self.results_frame = ctk.CTkScrollableFrame(self.main_frame, label_text="Found Files")
        self.results_frame.grid(row=3, column=0, sticky="nsew", pady=(0, 10))
        
        # Progress
        self.status_label = ctk.CTkLabel(self.main_frame, text="Ready", anchor="w")
        self.status_label.grid(row=4, column=0, sticky="ew")

        self.progressbar = ctk.CTkProgressBar(self.main_frame)
        self.progressbar.grid(row=5, column=0, sticky="ew", pady=10)
        self.progressbar.set(0)

        # Action Buttons
        self.actions_frame = ctk.CTkFrame(self.main_frame, fg_color="transparent")
        self.actions_frame.grid(row=6, column=0, sticky="ew")
        
        self.recover_btn = ctk.CTkButton(self.actions_frame, text="Recover Selected", command=self.recover_files, state="disabled", fg_color="green", hover_color="darkgreen")
        self.recover_btn.pack(side="right")

        self.found_file_widgets = [] # Tuples of (checkbox, file_info)

        # Load initial drives
        self.refresh_drives()

    def refresh_drives(self):
        # Clear existing
        for widget in self.drive_frame.winfo_children():
            widget.destroy()

        drives = self.disk_manager.get_drives()
        self.drive_buttons = []
        
        if not drives:
             self.header_label.configure(text="No drives found (Try running as Admin)")

        for drive in drives:
            # Create a card-like button for each drive
            text = f"{drive['model']} ({drive['size'] // (1024**3)} GB) - {drive['media_type']}"
            btn = ctk.CTkButton(
                self.drive_frame, 
                text=text, 
                command=lambda d=drive: self.select_drive(d),
                fg_color="transparent", 
                border_width=2, 
                text_color=("gray10", "gray90"),
                anchor="w"
            )
            btn.pack(fill="x", padx=5, pady=5)
            self.drive_buttons.append(btn)

    def select_drive(self, drive):
        self.selected_drive = drive
        self.header_label.configure(text=f"Selected: {drive['model']} ({drive['device_id']})")
        self.scan_btn.configure(state="normal")
        
        # Reset visual selection
        for btn in self.drive_buttons:
             btn.configure(fg_color="transparent")
        # Highlight selected (finding the button is tricky without ref, simplified for now)

    def start_scan(self):
        if not self.selected_drive:
            return

        # Get Start Sector
        try:
            val = self.start_sector_entry.get()
            start_sector = int(val) if val else 0
        except ValueError:
            start_sector = 0
            self.start_sector_entry.delete(0, "end")
            self.start_sector_entry.insert(0, "0")

        self.scan_btn.configure(state="disabled")
        self.stop_btn.configure(state="normal")
        self.recover_btn.configure(state="disabled")
        
        self.progressbar.set(0)
        
        # Clear previous results if starting from 0, otherwise maybe keep?
        # For simplicity, clear to avoid confusion unless user wants append?
        # Let's clear for now.
        for w in self.results_frame.winfo_children():
            w.destroy()
        self.found_file_widgets.clear()
        
        self.status_label.configure(text=f"Initializing scan from sector {start_sector}...")

        # Run scan in thread
        self.scan_thread = threading.Thread(target=self.run_scanner, args=(start_sector,))
        self.scan_thread.start()

    def stop_scan(self):
        if self.scanner:
            self.scanner.stop()
        self.status_label.configure(text="Stopping...")

    def run_scanner(self, start_sector=0):
        handle = self.disk_manager.get_drive_handle(self.selected_drive['device_id'])
        if not handle:
            self.status_label.configure(text="Error: Could not open drive (Need Admin?)")
            self.after(0, self.scan_finished)
            return

        # Calculate max sectors for progress bar if possible
        # Drive size in bytes // 512
        try:
            total_size = self.selected_drive['size']
            self.total_sectors = total_size // 512
        except:
             self.total_sectors = 0

        self.scanner.scan_drive(handle, start_sector=start_sector, callback=self.scan_callback)
        handle.close()
        self.after(0, self.scan_finished)

    def scan_callback(self, status, data):
        # Use after() to update GUI from thread
        self.after(0, lambda: self._update_gui(status, data))

    def _update_gui(self, status, data):
        if status == "found":
            # Add a checkbox for this file
            frame = self.results_frame
            
            # Label text
            text = f"File: {data['type'].upper()} | Sector: {data['sector']} | Size Limit: {data['size_limit']//1024}KB"
            
            chk = ctk.CTkCheckBox(frame, text=text)
            chk.pack(anchor="w", padx=10, pady=2)
            chk.select() # Select by default
            
            self.found_file_widgets.append((chk, data))
            
        elif status == "progress":
            current = data
            if self.total_sectors > 0:
                self.progressbar.set(current / self.total_sectors)
            else:
                self.progressbar.step()
                
            self.status_label.configure(text=f"Scanning sector {current}...")
        elif status == "error":
            self.status_label.configure(text=f"Error: {data}")
        elif status == "done":
            self.status_label.configure(text=f"Scan complete. Found {data} files.")

    def scan_finished(self):
        self.scan_btn.configure(state="normal")
        self.stop_btn.configure(state="disabled")
        if self.found_file_widgets:
            self.recover_btn.configure(state="normal")

    def recover_files(self):
        selected = [data for chk, data in self.found_file_widgets if chk.get() == 1]
        if not selected:
            self.status_label.configure(text="No files selected.")
            return

        # Open directory selector
        save_dir = ctk.filedialog.askdirectory(title="Select Recovery Location")
        if not save_dir:
            return

        self.status_label.configure(text="Recovering files... Please wait.")
        self.recover_btn.configure(state="disabled")

        # Run recovery in a thread
        threading.Thread(target=self._run_recovery, args=(selected, save_dir)).start()

    def _run_recovery(self, files, save_dir):
        handle = self.disk_manager.get_drive_handle(self.selected_drive['device_id'])
        if not handle:
             self.after(0, lambda: self.status_label.configure(text="Error opening drive for recovery."))
             return
        
        count = 0
        for info in files:
            filename = f"recovered_{info['sector']}.{info['type']}"
            path = os.path.join(save_dir, filename)
            
            success, msg = self.scanner.recover_file(handle, info, path)
            if success:
                count += 1
        
        handle.close()
        self.after(0, lambda: self._on_recovery_done(count))

    def _on_recovery_done(self, count):
        self.status_label.configure(text=f"Recovery Complete! Saved {count} files.")
        self.recover_btn.configure(state="normal")
