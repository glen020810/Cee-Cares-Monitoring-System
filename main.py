import sys
import os
import glob
import pandas as pd
import gspread
import urllib.request
import subprocess
import sys
import requests
import pdfkit
from oauth2client.service_account import ServiceAccountCredentials
from PyQt5.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QLineEdit, QPushButton,
    QFileDialog, QTableWidget, QTableWidgetItem, QLabel, QMessageBox,
    QInputDialog, QHBoxLayout, QDialog, QCheckBox, QHeaderView,
    QMenu, QToolButton, QSplashScreen
)
from PyQt5.QtGui import QPixmap, QFont, QIcon, QMovie, QColor, QPainter, QBrush, QPen
from PyQt5.QtCore import Qt, QThread, pyqtSignal, QSize, QPropertyAnimation, QRect, QCoreApplication, QTimer, QEventLoop
from PyQt5.QtWidgets import QComboBox, QWidget, QHBoxLayout, QLabel
from pathlib import Path
import sqlite3
import shutil
from datetime import datetime
import re
import tempfile


SPREADSHEET_NAME = '2025 General Monitoring'
SHEET_NAME = 'Clients'
PHOTO_DIR = 'photos'
DEVELOPER_PASSWORD = '123'
CURRENT_APP_VERSION = "1.0.0"
VERSION_URL = "https://raw.githubusercontent.com/yourusername/yourrepo/main/version.txt"

def get_unique_headers(headers):
    seen = {}
    unique_headers = []
    for h in headers:
        h = h.strip()
        if h in seen:
            seen[h] += 1
            unique_headers.append(f"{h} {seen[h]}")
        else:
            seen[h] = 1
            unique_headers.append(h)
    return unique_headers

def load_data_from_google_sheet():
    scope = ['https://spreadsheets.google.com/feeds', 'https://www.googleapis.com/auth/drive']
    creds = ServiceAccountCredentials.from_json_keyfile_name('credentials.json', scope)
    client = gspread.authorize(creds)
    sheet = client.open(SPREADSHEET_NAME).worksheet(SHEET_NAME)
    raw_data = sheet.get_all_values()

    if not raw_data or len(raw_data) < 2:
        return pd.DataFrame()

    headers = get_unique_headers(raw_data[0])
    data_rows = raw_data[1:]  # Just skip the first row (header)
    data = pd.DataFrame(data_rows, columns=headers)

    # ✅ Save a local backup
    try:
        data.to_excel("backup_data.xlsx", index=False, engine='openpyxl')
    except Exception as e:
        print(f"Failed to save backup: {e}")

    return data

def install_if_missing(package):
    try:
        __import__(package)
    except ImportError:
        print(f"Module '{package}' not found. Installing...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", package])

# Auto-install openpyxl
install_if_missing("openpyxl")


def get_latest_version_from_web():
    try:
        with urllib.request.urlopen(VERSION_URL) as response:
            return response.read().decode('utf-8').strip()
    except Exception:
        return None

class DataLoaderThread(QThread):
    data_loaded = pyqtSignal(pd.DataFrame)

    def run(self):
        try:
            sheet_url = "https://docs.google.com/spreadsheets/d/1_7Ibl_wST7_S1qoA1NUs7XqlAAebNxTGJWPi0Fr7pFY/export?format=csv&gid=1315361268"

            df = pd.read_csv(sheet_url)
            print("✅ Data loaded from Google Sheets.")
        except Exception as e:
            print(f"🌐 Failed to load from Google Sheets: {e}")
            try:
                df = pd.read_sql("SELECT * FROM client_data", sqlite3.connect("local_cache.db"))
                print("💾 Loaded data from SQLite cache.")
            except Exception as e2:
                print(f"❌ Failed to load from SQLite: {e2}")
                df = pd.DataFrame()

        self.data_loaded.emit(df)


class PhotoViewer(QDialog):
    def __init__(self, full_name, developer_mode=False):
        super().__init__()
        self.setWindowTitle(f"Photos - {full_name}")
        self.resize(500, 500)
        self.full_name = full_name.strip()
        self.developer_mode = developer_mode
        self.zoom_factor = 1.0
        self.zoom_toggle = False

        self.photo_dir = os.path.join(PHOTO_DIR, self.sanitize_filename(self.full_name))
        os.makedirs(self.photo_dir, exist_ok=True)

        self.layout = QVBoxLayout()
        self.setLayout(self.layout)

        self.photo_label = QLabel()
        self.photo_label.setAlignment(Qt.AlignCenter)
        self.photo_label.setStyleSheet("background-color: #222; border: 1px solid #444;")
        self.layout.addWidget(self.photo_label)

        self.photo_label.mouseDoubleClickEvent = self.handle_double_click

        self.photos = self.load_all_photos()
        self.current_index = 0
        self.update_photo_display()

        if self.developer_mode:
            self.attach_button = QPushButton("📎 Attach Photos")
            self.attach_button.clicked.connect(self.attach_photos)
            self.layout.addWidget(self.attach_button)

        if len(self.photos) > 1:
            self.next_button = QPushButton("➡️ Next Photo")
            self.next_button.clicked.connect(self.show_next_photo)
            self.layout.addWidget(self.next_button)

    @staticmethod
    def sanitize_filename(name):
        import re
        name = re.sub(r'[^\w\s.-]', '', name)
        return name.replace(' ', '_')

    def load_all_photos(self):
        name_pattern = os.path.join(self.photo_dir, "*.jpg")
        return sorted(glob.glob(name_pattern))

    def update_photo_display(self):
        if self.photos:
            image_path = self.photos[self.current_index]
            if os.path.exists(image_path):
                pixmap = QPixmap(image_path)
                if not pixmap.isNull():
                    scaled_pixmap = pixmap.scaled(
                        int(300 * self.zoom_factor),
                        int(300 * self.zoom_factor),
                        Qt.KeepAspectRatio,
                        Qt.SmoothTransformation
                    )
                    self.photo_label.setPixmap(scaled_pixmap)
                    return
        self.photo_label.setText("No photo found.")
        self.photo_label.setPixmap(QPixmap())

    def show_next_photo(self):
        if self.photos:
            self.current_index = (self.current_index + 1) % len(self.photos)
            self.zoom_factor = 1.0
            self.zoom_toggle = False
            self.update_photo_display()

    def attach_photos(self):
        files, _ = QFileDialog.getOpenFileNames(
            self,
            "Select Photos",
            "",
            "Image Files (*.jpg *.png *.jpeg)"
        )

        if files:
            os.makedirs(self.photo_dir, exist_ok=True)
            existing = sorted(glob.glob(os.path.join(self.photo_dir, "*.jpg")))
            next_index = len(existing) + 1

            for i, file_path in enumerate(files, start=next_index):
                new_path = os.path.join(self.photo_dir, f"{i}.jpg")
                shutil.copy(file_path, new_path)

            self.photos = self.load_all_photos()
            self.current_index = 0
            self.zoom_factor = 1.0
            self.zoom_toggle = False
            self.update_photo_display()

    def wheelEvent(self, event):
        if event.angleDelta().y() > 0:
            self.zoom_in()
        else:
            self.zoom_out()

    def zoom_in(self):
        self.zoom_factor += 0.1
        self.update_photo_display()

    def zoom_out(self):
        self.zoom_factor = max(0.1, self.zoom_factor - 0.1)
        self.update_photo_display()

    def handle_double_click(self, event):
        self.zoom_factor = 2.0 if not self.zoom_toggle else 1.0
        self.zoom_toggle = not self.zoom_toggle
        self.update_photo_display()

class ToggleSwitch(QWidget):
    toggled = pyqtSignal(bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(60, 30)
        self._checked = False
        self._circle_position = 3

        self.animation = QPropertyAnimation(self, b"")
        self.animation.setDuration(200)
        self.animation.valueChanged.connect(self._update_position)

        self.setCursor(Qt.PointingHandCursor)

    def mousePressEvent(self, event):
        self._checked = not self._checked
        self.animate()
        self.toggled.emit(self._checked)

    def animate(self):
        start = self._circle_position
        end = 33 if self._checked else 3
        self.animation.stop()
        self.animation.setStartValue(start)
        self.animation.setEndValue(end)
        self.animation.start()

    def _update_position(self, value):
        self._circle_position = value
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        # Background
        bg_color = QColor("#4cd964") if self._checked else QColor("#ccc")
        painter.setBrush(QBrush(bg_color))
        painter.setPen(Qt.NoPen)
        painter.drawRoundedRect(0, 0, 60, 30, 15, 15)

        # Circle
        circle_color = QColor("white")
        painter.setBrush(QBrush(circle_color))
        painter.setPen(QPen(Qt.black, 0.2))
        painter.drawEllipse(int(self._circle_position), 3, 24, 24)

    def isChecked(self):
        return self._checked

    def setChecked(self, checked):
        self._checked = checked
        self._circle_position = 33 if checked else 3
        self.update()

    def toggle_theme(self, checked):
        if checked:
            app.setStyleSheet(dark_style)
        else:
            app.setStyleSheet("")


class ClientApp(QWidget):
    def __init__(self, developer_mode=False):
        super().__init__()
        self.setWindowTitle("📋 CeeCares OPC")
        self.resize(1300, 750)
        self.developer_mode = developer_mode
        

        self.data = load_data_from_google_sheet()
        self.filtered_data = self.data.copy()

        self.layout = QVBoxLayout()
        self.setLayout(self.layout)

        # 🔎 Top Bar (Search, Theme, Menu)
        top_layout = QHBoxLayout()
        self.search_bar = QLineEdit()
        self.search_bar.setPlaceholderText("🔍 Search by Full Name or Member Code...")
        self.search_bar.setFixedWidth(400)
        self.search_bar.textChanged.connect(self.filter_data)
        top_layout.addWidget(self.search_bar)

        self.theme_switch = ToggleSwitch()
        self.theme_switch.toggled.connect(self.toggle_theme)
        top_layout.addWidget(QLabel(""))  # Optional moon icon
        top_layout.addWidget(self.theme_switch)
    

        self.menu_button = QToolButton()
        self.menu_button.setText("⋮")
        self.menu_button.setPopupMode(QToolButton.InstantPopup)
        self.menu_button.setStyleSheet("font-size: 24px; padding: 4px;")
        self.menu = QMenu()

        # Only show Check for Updates in developer mode
        if self.developer_mode:
            self.check_update_action = self.menu.addAction("🆕 Check for Updates")
            self.check_update_action.triggered.connect(self.check_for_updates)

        self.switch_mode_action = self.menu.addAction("🔁 Logout")
        self.exit_action = self.menu.addAction("🚪 Exit")
        self.menu_button.setMenu(self.menu)
        self.switch_mode_action.triggered.connect(self.logout)
        self.exit_action.triggered.connect(self.close)

        top_layout.addSpacing(20)
        top_layout.addWidget(self.menu_button)
        self.layout.addLayout(top_layout)

        # 🗂️ Table
        self.table = QTableWidget()
        self.table.cellDoubleClicked.connect(self.open_photo_viewer)
        self.table.setAlternatingRowColors(True)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.layout.addWidget(self.table)

        # 🔘 Button Bar
        button_layout = QHBoxLayout()
        self.refresh_button = QPushButton("🔄 Refresh")
        self.refresh_button.clicked.connect(self.refresh_data)
        button_layout.addWidget(self.refresh_button)

        # Only show Export buttons in developer mode
        if self.developer_mode:
            self.export_excel_button = QPushButton("📁 Export to Excel")
            self.export_excel_button.clicked.connect(self.export_to_excel)

            self.export_pdf_button = QPushButton("🧾 Export to PDF")
            self.export_pdf_button.clicked.connect(self.export_to_pdf)

            for btn in [self.refresh_button, self.export_excel_button, self.export_pdf_button]:
                btn.setStyleSheet("""
                    QPushButton {
                        padding: 12px 24px;
                        border-radius: 10px;
                        background-color: #0078D7;
                        color: white;
                        font-weight: bold;
                    }
                    QPushButton:hover {
                        background-color: #005bb5;
                    }
                """)

            button_layout.addWidget(self.export_excel_button)
            button_layout.addWidget(self.export_pdf_button)
        else:
            # Style refresh button even in viewer mode
            self.refresh_button.setStyleSheet("""
                QPushButton {
                    padding: 12px 24px;
                    border-radius: 10px;
                    background-color: #0078D7;
                    color: white;
                    font-weight: bold;
                }
                QPushButton:hover {
                    background-color: #005bb5;
                }
            """)

        self.layout.addLayout(button_layout)

        # ⏳ Loading Overlay
        self.loading_overlay = QWidget(self)
        self.loading_overlay.setStyleSheet("background-color: rgba(0, 0, 0, 0);")
        self.loading_overlay.setVisible(False)

        self.spinner = QLabel(self.loading_overlay)
        self.spinner.setAlignment(Qt.AlignCenter)
        self.spinner_movie = QMovie("spinner.gif")
        self.spinner.setMovie(self.spinner_movie)
        self.spinner_movie.setScaledSize(QSize(64, 64))
        self.spinner_movie.setCacheMode(QMovie.CacheAll)

        loading_layout = QVBoxLayout(self.loading_overlay)
        loading_layout.addStretch()
        loading_layout.addWidget(self.spinner, alignment=Qt.AlignCenter)
        loading_layout.addStretch()

        self.display_data()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.loading_overlay.setGeometry(self.rect())

    def show_loading(self):
        self.loading_overlay.setGeometry(self.rect())
        self.loading_overlay.setVisible(True)
        self.spinner_movie.start()

    def hide_loading(self):
        self.loading_overlay.setVisible(False)
        self.spinner_movie.stop()

    def toggle_theme(self):
        if self.theme_switch.isChecked():
            app.setStyleSheet(dark_style)
        else:
            app.setStyleSheet("")

    def switch_mode(self):
        self.close()
        python = sys.executable
        os.execl(python, python, *sys.argv)
        
    def get_current_version(self):
        try:
            if getattr(sys, 'frozen', False):
                # If bundled by PyInstaller
                base_path = Path(sys.executable).parent
            else:
                # Normal python script
                base_path = Path(__file__).parent

            version_file = base_path / "version.txt"
        
            with open(version_file, "r") as f:
                return f.read().strip()
        except Exception:
            return "Unknown"


    def check_for_updates(self):
        current_version = self.get_current_version()
        version_url = "https://raw.githubusercontent.com/glen020810/database/main/version.txt"

        try:
            response = requests.get(version_url, timeout=10)
            if response.status_code == 200:
                latest_version = response.text.strip()
                if latest_version != current_version:
                    reply = QMessageBox.question(
                        self,
                        "Update Available",
                        f"A new version {latest_version} is available.\nDo you want to download and update now?",
                        QMessageBox.Yes | QMessageBox.No
                    )
                    if reply == QMessageBox.Yes:
                        installer_url = f"https://github.com/glen020810/database/releases/download/v{latest_version}/DatabaseApp.exe"
                        self.download_and_install_update(installer_url)
                else:
                    QMessageBox.information(
                        self,
                        "Up to Date",
                        f"✅ Your application is already updated to version {current_version}."
                    )
            else:
                QMessageBox.warning(self, "Update Error", f"Failed to check for updates. Server responded with {response.status_code}.")
        except Exception as e:
            QMessageBox.critical(self, "Update Error", f"❌ Failed to check updates:\n{e}")

    def download_and_install_update(self, installer_url):
        try:
            temp_dir = tempfile.gettempdir()
            installer_path = Path(temp_dir) / "DatabaseApp.exe"

            with requests.get(installer_url, stream=True, timeout=30) as r:
                r.raise_for_status()
                with open(installer_path, 'wb') as f:
                    for chunk in r.iter_content(chunk_size=8192):
                        f.write(chunk)

            QMessageBox.information(self, "Update", "The app will now update and restart.")

            subprocess.Popen([str(installer_path), "/VERYSILENT", "/NORESTART"])
            os._exit(0)

        except Exception as e:
            QMessageBox.critical(self, "Update Failed", str(e))
    
    def download_and_replace_exe(self, download_url):
        try:
            temp_dir = tempfile.gettempdir()
            new_exe_path = Path(temp_dir) / "main.exe.new"
            bat_path = Path(temp_dir) / "launch_updater.bat"

            with requests.get(download_url, stream=True, timeout=15) as r:
                r.raise_for_status()
                with open(new_exe_path, 'wb') as f:
                    for chunk in r.iter_content(chunk_size=8192):
                        f.write(chunk)

            current_exe_path = Path(sys.argv[0])
            updater_path = current_exe_path.parent / "updater.exe"

            with open(bat_path, "w") as f:
                f.write(f"""@echo off
    timeout /t 2 > nul
    start "" "{updater_path}" "{new_exe_path}" "{current_exe_path}"
    exit
    """)

            subprocess.Popen([str(bat_path)], shell=True)
            os._exit(0)  # Force close the app to unlock .exe

        except Exception as e:
            print(f"Update error: {e}")

    def launch_updater(self, new_exe_path):
        try:
            updater_path = Path(sys.argv[0]).parent / "updater.exe"
            if not updater_path.exists():
                QMessageBox.critical(self, "Updater Missing", f"Cannot find updater.exe at:\n{updater_path}")
                return

            print(f"🚀 Launching updater with: {new_exe_path}")
            subprocess.Popen([str(updater_path), str(new_exe_path)], shell=False)
            QMessageBox.information(self, "Restarting", "The app will now close to complete the update.")
            QCoreApplication.quit()

        except Exception as e:
            QMessageBox.critical(self, "Launch Error", f"Failed to launch updater.\n\n{e}")

    def refresh_data(self):
        self.show_loading()
        self.loader_thread = DataLoaderThread()
        self.loader_thread.data_loaded.connect(self.on_data_loaded)
        self.loader_thread.start()

    def on_data_loaded(self, df):
        if df.empty:
            print("⚠️ No data loaded.")
            self.hide_loading()
            return

        self.data = df
        self.save_to_sqlite(df)  # Optional backup
        self.filter_data()
        self.hide_loading()

        
    def on_loader_finished(self):
        if self.loader_thread.data is None:
            fallback_data = self.load_from_sqlite()
            if fallback_data is not None:
                self.data = fallback_data
                self.filter_data()
            else:
                QMessageBox.critical(self, "Error", "❌ Cannot load data from Google Sheet or local SQLite.")
        self.hide_loading()


    def filter_data(self):
        keyword = self.search_bar.text().lower().strip()
        full_name_col = next((col for col in self.data.columns if 'full name' in col.lower()), None)
        member_code_col = next((col for col in self.data.columns if 'member code' in col.lower()), None)

        if full_name_col and member_code_col:
            temp_df = self.data.copy()
            temp_df[full_name_col] = temp_df[full_name_col].astype(str).str.title()
            condition = temp_df[full_name_col].str.lower().str.contains(keyword) | temp_df[member_code_col].str.lower().str.contains(keyword)
            self.filtered_data = temp_df[condition]
        else:
            self.filtered_data = self.data.copy()

        self.display_data()

    def display_data(self):
        self.table.setUpdatesEnabled(False)
        self.table.clearContents()
        self.table.setRowCount(len(self.filtered_data))
        self.table.setColumnCount(len(self.filtered_data.columns))
        self.table.setHorizontalHeaderLabels(self.filtered_data.columns)

        clean_data = self.filtered_data.fillna("")

        for row in range(len(clean_data)):
            for col in range(len(clean_data.columns)):
                value = clean_data.iloc[row, col]
                item = str(value)
                self.table.setItem(row, col, QTableWidgetItem(item))

        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.Interactive)
        for col in range(self.table.columnCount()):
            self.table.setColumnWidth(col, 150)

        self.table.setUpdatesEnabled(True)


    def open_photo_viewer(self, row, col):
        full_name_col = next((col for col in self.filtered_data.columns if 'full name' in col.lower()), None)
        if not full_name_col:
            return
        full_name = self.filtered_data.iloc[row][full_name_col].title()
        dialog = PhotoViewer(full_name, self.developer_mode)
        dialog.exec_()

    def export_to_excel(self):
        if not self.developer_mode:
            return
        file_path, _ = QFileDialog.getSaveFileName(self, "Save Excel", "", "Excel Files (*.xlsx)")
        if file_path:
            if not file_path.endswith(".xlsx"):
                file_path += ".xlsx"
        try:
            self.filtered_data.to_excel(file_path, index=False, engine='openpyxl')
            QMessageBox.information(self, "Success", "✅ Data exported to Excel successfully.")
        except Exception as e:
            QMessageBox.warning(self, "Export Failed", f"❌ Failed to export to Excel:\n{e}")

    def export_to_pdf(self):
        if not self.developer_mode:
            return
        try:
        
            file_path, _ = QFileDialog.getSaveFileName(self, "Save PDF", "", "PDF Files (*.pdf)")
            if file_path:
                if not file_path.endswith(".pdf"):
                    file_path += ".pdf"

            html = self.filtered_data.to_html(index=False)
            config = pdfkit.configuration(wkhtmltopdf='C:/Program Files/wkhtmltopdf/bin/wkhtmltopdf.exe')  # Update path if different
            pdfkit.from_string(html, file_path, configuration=config)
            QMessageBox.information(self, "Success", "✅ PDF exported successfully.")
        except ImportError:
                QMessageBox.warning(self, "Missing Library", "❌ Please install 'pdfkit' and 'wkhtmltopdf' to use PDF export.")
        except Exception as e:
                QMessageBox.critical(self, "Error", f"❌ Failed to export PDF:\n{e}")
        
    def logout(self):
        try:
            self.close()  # Close main window

            mode = ask_mode()  # Show the mode selection dialog again

            # Relaunch the main app window
            self.new_window = ClientApp(developer_mode=(mode == "Editor"))
            self.new_window.show()

        except Exception as e:
            import traceback
            traceback.print_exc()
            QMessageBox.critical(None, "Logout Error", f"An error occurred:\n\n{str(e)}")

    def save_to_sqlite(self, df, db_path="local_cache.db"):
        if df.empty:
            print("⚠️ Skipped saving: DataFrame is empty.")
            return

        try:
            conn = sqlite3.connect(db_path)
            df.to_sql("client_data", conn, if_exists="replace", index=False)
            conn.close()
            print("✅ Data cached in SQLite.")

            # Backup section
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            backup_path = f"backups/backup_{timestamp}.db"
            os.makedirs("backups", exist_ok=True)
            shutil.copy(db_path, backup_path)
            print(f"🗂️ Backup created: {backup_path}")

        except Exception as e:
            print(f"❌ Failed to save to SQLite or backup: {e}")

                
    def load_from_sqlite(self, db_path="local_cache.db"):
        try:
            conn = sqlite3.connect(db_path)
            df = pd.read_sql_query("SELECT * FROM client_data", conn)
            conn.close()
            print("📂 Loaded data from local SQLite cache.")
            return df
        except Exception as e:
            print(f"❌ Failed to load from SQLite: {e}")
            return None

class ModeDialog(QDialog):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Select Mode")
        self.setFixedSize(400, 250)
        self.setStyleSheet("""
            QDialog {
                background-color: #f9f9f9;
                color: #333;
                font-family: 'Segoe UI';
                font-size: 14px;
                border-radius: 10px;
            }
            QLabel {
                margin-top: 10px;
                font-weight: bold;
            }
            QComboBox, QLineEdit {
                padding: 8px;
                border: 1px solid #ccc;
                border-radius: 6px;
                background-color: white;
                color: #333;
            }
            QPushButton {
                margin-top: 15px;
                padding: 8px;
                background-color: #0078D7;
                color: white;
                border: none;
                border-radius: 6px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #005bb5;
            }
        """)

        layout = QVBoxLayout(self)

        self.mode_label = QLabel("Select Mode:")
        self.mode_combo = QComboBox()
        self.mode_combo.addItems(["Viewer", "Editor"])
        self.mode_combo.currentIndexChanged.connect(self.toggle_password)

        self.password_label = QLabel("Password:")
        self.password_input = QLineEdit()
        self.password_input.setEchoMode(QLineEdit.Password)

        self.password_label.setVisible(False)
        self.password_input.setVisible(False)

        self.ok_button = QPushButton("Continue")
        self.ok_button.clicked.connect(self.accept)

        layout.addWidget(self.mode_label)
        layout.addWidget(self.mode_combo)
        layout.addWidget(self.password_label)
        layout.addWidget(self.password_input)
        layout.addWidget(self.ok_button)

    def toggle_password(self, index):
        is_editor = self.mode_combo.currentText() == "Editor"
        self.password_label.setVisible(is_editor)
        self.password_input.setVisible(is_editor)

    def get_selection(self):
        return self.mode_combo.currentText(), self.password_input.text()


def ask_mode():
    while True:
        dialog = ModeDialog()
        if dialog.exec_() == QDialog.Accepted:
            mode, password = dialog.get_selection()
            if mode == "Editor" and password != DEVELOPER_PASSWORD:
                QMessageBox.warning(None, "Access Denied", "❌ Incorrect password.")
                continue  # Balik sa dialog
            return mode
        else:
            sys.exit()



dark_style = """
QWidget { background-color: #121212; color: #f0f0f0; font-family: 'Segoe UI'; font-size: 14px; }
QLineEdit, QDialog { background-color: #1e1e1e; border: 1px solid #333; padding: 5px; color: #f0f0f0; }
QTableWidget { background-color: white; color: black; }
QPushButton { background-color: #2c2c2c; border: 1px solid #444; padding: 5px 10px; border-radius: 6px; }
QPushButton:hover { background-color: #3c3c3c; }
QHeaderView::section { background-color: #333; color: white; }
"""

if __name__ == "__main__":
    app = QApplication(sys.argv)

    # Splash screen setup
    splash_pix = QPixmap("CeeCare.png").scaled(500, 500, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    splash = QSplashScreen(splash_pix, Qt.WindowStaysOnTopHint)
    splash.setWindowFlag(Qt.FramelessWindowHint)
    splash.setEnabled(False)
    splash.show()
    app.processEvents()

    # Create a single-shot QEventLoop to wait 3 seconds
    loop = QEventLoop()
    QTimer.singleShot(5000, loop.quit)
    loop.exec_()

    # After splash, close it and show the mode selector
    splash.close()

    mode = ask_mode()
    is_dev = mode == "Editor"

    # Show main window
    window = ClientApp(developer_mode=is_dev)
    app.setStyleSheet("")
    window.show()

    sys.exit(app.exec_())
