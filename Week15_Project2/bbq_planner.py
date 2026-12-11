"""BBQ Cook Log — v1.0 prototype (in-memory only).

Install the GUI dependency on Windows with: py -m pip install customtkinter
Run with: py bbq_planner.py
"""

import re
import tkinter.messagebox as messagebox

import customtkinter as ctk


class BBQPlanner(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("BBQ Cook Log")
        self.geometry("760x680")
        self.minsize(620, 580)

        ctk.set_appearance_mode("system")
        ctk.set_default_color_theme("green")

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        ctk.CTkLabel(
            self, text="BBQ Cook Log", font=ctk.CTkFont(size=28, weight="bold")
        ).grid(row=0, column=0, padx=24, pady=(22, 4), sticky="w")
        ctk.CTkLabel(
            self,
            text="Record your cook details. Entries stay in this window for this session.",
            text_color=("gray35", "gray70"),
        ).grid(row=1, column=0, padx=24, pady=(0, 16), sticky="w")

        form = ctk.CTkFrame(self)
        form.grid(row=2, column=0, padx=24, pady=(0, 16), sticky="new")
        form.grid_columnconfigure(1, weight=1)

        self.entries = {}
        fields = [
            ("Meat Cut", "e.g., Brisket, Pork Butt, Ribs"),
            ("Weight (lbs)", "e.g., 12.5"),
            ("Pit Temperature (°F)", "e.g., 250"),
            ("Start Time (HH:MM)", "e.g., 06:30"),
            ("Target Internal Temp (°F)", "e.g., 203"),
        ]
        for row, (label, placeholder) in enumerate(fields):
            ctk.CTkLabel(form, text=label).grid(
                row=row, column=0, padx=(18, 12), pady=9, sticky="w"
            )
            entry = ctk.CTkEntry(form, placeholder_text=placeholder, height=36)
            entry.grid(row=row, column=1, padx=(0, 18), pady=9, sticky="ew")
            self.entries[label] = entry

        ctk.CTkButton(
            form, text="Log Cook", height=40, command=self.log_cook
        ).grid(row=len(fields), column=0, columnspan=2, padx=18, pady=(10, 18), sticky="ew")

        ctk.CTkLabel(
            self, text="Cook Log", font=ctk.CTkFont(size=19, weight="bold")
        ).grid(row=3, column=0, padx=24, pady=(0, 8), sticky="w")
        self.log = ctk.CTkTextbox(self, wrap="word", state="disabled")
        self.log.grid(row=4, column=0, padx=24, pady=(0, 24), sticky="nsew")
        self.grid_rowconfigure(4, weight=1)

    def log_cook(self):
        values = {name: entry.get().strip() for name, entry in self.entries.items()}
        if any(not value for value in values.values()):
            messagebox.showerror("Missing details", "Please fill in all five fields.", parent=self)
            return

        try:
            weight = float(values["Weight (lbs)"])
            pit_temp = float(values["Pit Temperature (°F)"])
            target_temp = float(values["Target Internal Temp (°F)"])
            if weight <= 0 or pit_temp <= 0 or target_temp <= 0:
                raise ValueError
        except ValueError:
            messagebox.showerror(
                "Invalid number", "Weight and temperatures must be positive numbers.", parent=self
            )
            return

        if not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", values["Start Time (HH:MM)"]):
            messagebox.showerror(
                "Invalid time", "Enter the start time in 24-hour HH:MM format, such as 06:30.", parent=self
            )
            return

        lines = [f"{name}: {value}" for name, value in values.items()]
        self.log.configure(state="normal")
        if self.log.get("1.0", "end").strip():
            self.log.insert("end", "\n" + "─" * 42 + "\n")
        self.log.insert("end", "\n".join(lines) + "\n")
        self.log.see("end")
        self.log.configure(state="disabled")

        for entry in self.entries.values():
            entry.delete(0, "end")


if __name__ == "__main__":
    BBQPlanner().mainloop()
