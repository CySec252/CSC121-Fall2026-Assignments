"""BBQ Cook Log — estimated timing and local SQLite history.

Install the GUI dependency on Windows with: py -m pip install customtkinter
Run with: py bbq_planner.py

Cook duration is a rough planning estimate, not a food-safety guarantee.
The simple model uses hours per pound at 250°F, adjusted inversely for pit
temperature. Real cook times vary with meat shape, thickness, pit behavior,
wrapping, and other conditions. Always use a thermometer to judge doneness.
"""

from datetime import datetime, timedelta
import math
from pathlib import Path
import re
import sqlite3
import tkinter.messagebox as messagebox

import customtkinter as ctk


DB_PATH = Path(__file__).resolve().with_name("bbq_cooks.db")

# Approximate planning rates at a 250°F pit temperature, in hours per pound.
# These are deliberately simple, editable rules of thumb.
HOURS_PER_POUND = {
    "brisket": 1.25,
    "pork butt": 1.5,
    "pork shoulder": 1.5,
    "ribs": 0.75,
}
DEFAULT_HOURS_PER_POUND = 1.0


def estimate_duration(meat_cut, weight_lbs, pit_temp_f):
    """Return an approximate duration in hours using the rules above."""
    cut = meat_cut.casefold()
    rate = next(
        (hours for name, hours in HOURS_PER_POUND.items() if name in cut),
        DEFAULT_HOURS_PER_POUND,
    )
    return weight_lbs * rate * (250.0 / pit_temp_f)


class BBQPlanner(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("BBQ Cook Log")
        self.geometry("760x700")
        self.minsize(620, 600)

        ctk.set_appearance_mode("system")
        ctk.set_default_color_theme("green")

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(4, weight=1)

        ctk.CTkLabel(
            self, text="BBQ Cook Log", font=ctk.CTkFont(size=28, weight="bold")
        ).grid(row=0, column=0, padx=24, pady=(22, 4), sticky="w")
        ctk.CTkLabel(
            self,
            text="Log a cook and get a rough timing estimate. History is saved on this computer.",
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

        self.database_ready = self.initialize_database()
        if self.database_ready:
            self.load_cooks()

    def connect(self):
        return sqlite3.connect(DB_PATH, timeout=10)

    def initialize_database(self):
        try:
            with self.connect() as connection:
                connection.execute(
                    """CREATE TABLE IF NOT EXISTS cooks (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        meat_cut TEXT NOT NULL,
                        weight_lbs REAL NOT NULL,
                        pit_temp_f REAL NOT NULL,
                        start_time TEXT NOT NULL,
                        target_temp_f REAL NOT NULL,
                        estimated_hours REAL NOT NULL,
                        estimated_finish TEXT NOT NULL,
                        logged_at TEXT NOT NULL
                    )"""
                )
            return True
        except (sqlite3.Error, OSError) as error:
            messagebox.showerror(
                "Database error",
                f"Could not open or initialize the cook database:\n{error}\n\n"
                f"Database path: {DB_PATH}",
                parent=self,
            )
            return False

    @staticmethod
    def cook_text(row):
        (meat_cut, weight, pit_temp, start_time, target_temp,
         duration_hours, finish_iso, _logged_at) = row
        finish = datetime.fromisoformat(finish_iso)
        return (
            f"Meat Cut: {meat_cut}\n"
            f"Weight (lbs): {weight:g}\n"
            f"Pit Temperature (°F): {pit_temp:g}\n"
            f"Start Time (HH:MM): {start_time}\n"
            f"Target Internal Temp (°F): {target_temp:g}\n"
            f"Estimated Duration: {duration_hours:.1f} hours\n"
            f"Estimated Finish: {finish.strftime('%I:%M %p on %b %d').lstrip('0')}\n"
        )

    def append_to_log(self, text):
        self.log.configure(state="normal")
        if self.log.get("1.0", "end").strip():
            self.log.insert("end", "\n" + "─" * 42 + "\n")
        self.log.insert("end", text + "\n")
        self.log.see("end")
        self.log.configure(state="disabled")

    def load_cooks(self):
        try:
            with self.connect() as connection:
                rows = connection.execute(
                    """SELECT meat_cut, weight_lbs, pit_temp_f, start_time,
                              target_temp_f, estimated_hours, estimated_finish, logged_at
                       FROM cooks ORDER BY id"""
                ).fetchall()
            for row in rows:
                try:
                    self.append_to_log(self.cook_text(row))
                except (ValueError, TypeError, OverflowError) as error:
                    # Keep one malformed or manually edited row from hiding the rest.
                    print(f"Skipping invalid cook record: {error}")
        except (sqlite3.Error, OSError) as error:
            messagebox.showerror(
                "Database error", f"Could not load saved cooks:\n{error}", parent=self
            )

    def log_cook(self):
        values = {name: entry.get().strip() for name, entry in self.entries.items()}
        if any(not value for value in values.values()):
            messagebox.showerror("Missing details", "Please fill in all five fields.", parent=self)
            return

        try:
            weight = float(values["Weight (lbs)"])
            pit_temp = float(values["Pit Temperature (°F)"])
            target_temp = float(values["Target Internal Temp (°F)"])
            if not all(math.isfinite(number) for number in (weight, pit_temp, target_temp)):
                raise ValueError
        except ValueError:
            messagebox.showerror(
                "Invalid number", "Enter ordinary numeric values. NaN and infinity are not valid.", parent=self
            )
            return

        if not 0.1 <= weight <= 500:
            messagebox.showerror(
                "Weight out of range", "Weight must be between 0.1 and 500 lbs.", parent=self
            )
            return
        if not 100 <= pit_temp <= 1000:
            messagebox.showerror(
                "Pit temperature out of range",
                "Pit temperature must be between 100°F and 1000°F.", parent=self
            )
            return
        if not 32 <= target_temp <= 300:
            messagebox.showerror(
                "Target temperature out of range",
                "Target internal temperature must be between 32°F and 300°F.", parent=self
            )
            return
        meat_cut = values["Meat Cut"]
        if len(meat_cut) > 80:
            messagebox.showerror(
                "Meat cut too long", "Meat Cut must be 80 characters or fewer.", parent=self
            )
            return

        start_text = values["Start Time (HH:MM)"]
        if not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", start_text):
            messagebox.showerror(
                "Invalid time", "Enter the start time in 24-hour HH:MM format, such as 06:30.", parent=self
            )
            return

        duration_hours = estimate_duration(meat_cut, weight, pit_temp)
        if not math.isfinite(duration_hours) or duration_hours > 24 * 365:
            messagebox.showerror(
                "Estimate out of range",
                "These values produce an impractical estimate. Check weight and pit temperature.",
                parent=self,
            )
            return
        try:
            start_clock = datetime.strptime(start_text, "%H:%M").time()
            start_datetime = datetime.combine(datetime.now().date(), start_clock)
            finish_datetime = start_datetime + timedelta(hours=duration_hours)
        except (ValueError, OverflowError):
            messagebox.showerror(
                "Could not calculate finish time",
                "Check the start time and cook values, then try again.", parent=self
            )
            return
        finish_iso = finish_datetime.isoformat(timespec="minutes")
        logged_at = datetime.now().isoformat(timespec="seconds")

        record = (
            meat_cut, weight, pit_temp, start_text, target_temp,
            duration_hours, finish_iso, logged_at,
        )
        try:
            with self.connect() as connection:
                connection.execute(
                    """INSERT INTO cooks (
                           meat_cut, weight_lbs, pit_temp_f, start_time, target_temp_f,
                           estimated_hours, estimated_finish, logged_at
                       ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                    record,
                )
        except (sqlite3.Error, OSError) as error:
            messagebox.showerror(
                "Database error", f"Could not save this cook:\n{error}", parent=self
            )
            return

        self.database_ready = True
        self.append_to_log(self.cook_text(record))
        for entry in self.entries.values():
            entry.delete(0, "end")


if __name__ == "__main__":
    BBQPlanner().mainloop()
