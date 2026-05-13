import sys
import psutil
import datetime
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QTableView, QLineEdit, QPushButton, QLabel, QSplitter, QTextEdit,
    QHeaderView, QMessageBox, QMenu
)
from PyQt6.QtCore import (
    Qt, QAbstractTableModel, QSortFilterProxyModel, QTimer
)
from PyQt6.QtGui import QAction

class ProcessTableModel(QAbstractTableModel):
    def __init__(self, data=None):
        super().__init__()
        self._data = data or []
        self._headers = ["PID", "Name", "User", "CPU %", "Memory %", "Status"]

    def data(self, index, role):
        if role == Qt.ItemDataRole.DisplayRole:
            return self._data[index.row()][index.column()]
        elif role == Qt.ItemDataRole.TextAlignmentRole:
            if index.column() in (0, 3, 4):
                return Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
            return Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        return None

    def rowCount(self, index=None):
        return len(self._data)

    def columnCount(self, index=None):
        return len(self._headers)

    def headerData(self, section, orientation, role):
        if role == Qt.ItemDataRole.DisplayRole:
            if orientation == Qt.Orientation.Horizontal:
                return self._headers[section]
        return None

    def update_data(self, new_data):
        self.beginResetModel()
        self._data = new_data
        self.endResetModel()

    def get_pid_at(self, row):
        return self._data[row][0]

class ProcessViewer(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("ps-view - Process Viewer")
        self.resize(1000, 700)

        # Central widget and layout
        self.central_widget = QWidget()
        self.setCentralWidget(self.central_widget)
        self.layout = QVBoxLayout(self.central_widget)

        # Top bar: Search and buttons
        self.top_bar = QHBoxLayout()
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search processes (Name, PID, User)...")
        self.search_input.textChanged.connect(self.filter_processes)
        
        self.kill_btn = QPushButton("Kill Process (SIGTERM)")
        self.kill_btn.setEnabled(False)
        self.kill_btn.clicked.connect(self.kill_selected_process)
        
        self.force_kill_btn = QPushButton("Force Kill (SIGKILL)")
        self.force_kill_btn.setEnabled(False)
        self.force_kill_btn.clicked.connect(self.force_kill_selected_process)

        self.refresh_btn = QPushButton("Refresh Now")
        self.refresh_btn.clicked.connect(self.refresh_data)

        self.top_bar.addWidget(QLabel("Search:"))
        self.top_bar.addWidget(self.search_input)
        self.top_bar.addWidget(self.kill_btn)
        self.top_bar.addWidget(self.force_kill_btn)
        self.top_bar.addWidget(self.refresh_btn)
        self.layout.addLayout(self.top_bar)

        # Splitter for table and details
        self.splitter = QSplitter(Qt.Orientation.Vertical)
        self.layout.addWidget(self.splitter)

        # Table
        self.table_view = QTableView()
        self.table_view.setSelectionBehavior(QTableView.SelectionBehavior.SelectRows)
        self.table_view.setSelectionMode(QTableView.SelectionMode.SingleSelection)
        self.table_view.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        self.table_view.horizontalHeader().setStretchLastSection(True)
        self.table_view.setSortingEnabled(True)
        self.table_view.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.table_view.customContextMenuRequested.connect(self.show_context_menu)

        # Model
        self.model = ProcessTableModel([])
        self.proxy_model = QSortFilterProxyModel()
        self.proxy_model.setSourceModel(self.model)
        self.proxy_model.setFilterKeyColumn(-1) # Search all columns
        self.proxy_model.setFilterCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self.table_view.setModel(self.proxy_model)

        self.table_view.selectionModel().selectionChanged.connect(self.on_selection_changed)

        self.splitter.addWidget(self.table_view)

        # Details view
        self.details_view = QTextEdit()
        self.details_view.setReadOnly(True)
        self.details_view.setPlaceholderText("Select a process to view details...")
        self.splitter.addWidget(self.details_view)
        
        self.splitter.setSizes([500, 200])

        # Status bar
        self.statusBar().showMessage("Initializing...")

        # Data collection globals
        self.selected_pid = None
        
        # Initialize cpu percent
        for p in psutil.process_iter(['pid']):
            try:
                p.cpu_percent()
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass
                
        self.refresh_data()

        # Timer for auto-refresh
        self.timer = QTimer()
        self.timer.timeout.connect(self.refresh_data)
        self.timer.start(2000) # 2 seconds

    def filter_processes(self, text):
        self.proxy_model.setFilterFixedString(text)

    def refresh_data(self):
        new_data = []
        for p in psutil.process_iter(['pid', 'name', 'username', 'cpu_percent', 'memory_percent', 'status']):
            try:
                info = p.info
                # Handle possible None values
                pid = info['pid']
                name = info['name'] or ""
                user = info['username'] or ""
                cpu = info['cpu_percent'] or 0.0
                mem = info['memory_percent'] or 0.0
                status = info['status'] or ""
                
                new_data.append([pid, name, user, f"{cpu:.1f}", f"{mem:.1f}", status])
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                pass
        
        # Store current selection to restore it after reset
        selected_row = -1
        if self.selected_pid is not None:
            for row, row_data in enumerate(new_data):
                if row_data[0] == self.selected_pid:
                    selected_row = row
                    break
                    
        self.model.update_data(new_data)
        self.statusBar().showMessage(f"Total Processes: {len(new_data)} | Last updated: {datetime.datetime.now().strftime('%H:%M:%S')}")

        if selected_row >= 0:
            # Need to map from source model to proxy model
            source_index = self.model.index(selected_row, 0)
            proxy_index = self.proxy_model.mapFromSource(source_index)
            if proxy_index.isValid():
                self.table_view.selectionModel().blockSignals(True)
                self.table_view.selectRow(proxy_index.row())
                self.table_view.selectionModel().blockSignals(False)
        elif self.selected_pid is not None:
             # Process is gone
             self.selected_pid = None
             self.on_selection_changed(None, None)
             
        # Update details if a process is selected (could have new cpu/mem use)
        self.update_details()

    def on_selection_changed(self, selected, deselected):
        indexes = self.table_view.selectionModel().selectedRows()
        if indexes:
            proxy_index = indexes[0]
            source_index = self.proxy_model.mapToSource(proxy_index)
            self.selected_pid = self.model.get_pid_at(source_index.row())
            self.kill_btn.setEnabled(True)
            self.force_kill_btn.setEnabled(True)
            self.update_details()
        else:
            self.selected_pid = None
            self.kill_btn.setEnabled(False)
            self.force_kill_btn.setEnabled(False)
            self.details_view.clear()

    def update_details(self):
        if self.selected_pid is None:
            return
            
        try:
            p = psutil.Process(self.selected_pid)
            
            # Gather details
            details = []
            details.append(f"<b>PID:</b> {p.pid}")
            details.append(f"<b>Name:</b> {p.name()}")
            details.append(f"<b>Status:</b> {p.status()}")
            try:
                details.append(f"<b>User:</b> {p.username()}")
            except psutil.AccessDenied:
                details.append("<b>User:</b> Access Denied")
                
            try:
                ct = datetime.datetime.fromtimestamp(p.create_time()).strftime("%Y-%m-%d %H:%M:%S")
                details.append(f"<b>Created:</b> {ct}")
            except psutil.AccessDenied:
                pass
                
            try:
                details.append(f"<b>CWD:</b> {p.cwd()}")
            except psutil.AccessDenied:
                details.append("<b>CWD:</b> Access Denied")
                
            try:
                cmdline = p.cmdline()
                details.append(f"<b>Command Line:</b> {' '.join(cmdline)}")
            except psutil.AccessDenied:
                details.append("<b>Command Line:</b> Access Denied")
                
            try:
                details.append(f"<b>Threads:</b> {p.num_threads()}")
            except psutil.AccessDenied:
                pass
                
            try:
                conn_count = len(p.net_connections())
                details.append(f"<b>Network Connections:</b> {conn_count}")
            except psutil.AccessDenied:
                details.append("<b>Network Connections:</b> Access Denied")
                
            try:
                files_count = len(p.open_files())
                details.append(f"<b>Open Files:</b> {files_count}")
            except psutil.AccessDenied:
                details.append("<b>Open Files:</b> Access Denied")

            self.details_view.setHtml("<br>".join(details))
            
        except psutil.NoSuchProcess:
            self.details_view.setHtml("<b>Process no longer exists.</b>")
            self.selected_pid = None

    def show_context_menu(self, position):
        indexes = self.table_view.selectionModel().selectedRows()
        if indexes:
            menu = QMenu()
            kill_action = QAction("Kill (SIGTERM)", self)
            kill_action.triggered.connect(self.kill_selected_process)
            menu.addAction(kill_action)
            
            force_kill_action = QAction("Force Kill (SIGKILL)", self)
            force_kill_action.triggered.connect(self.force_kill_selected_process)
            menu.addAction(force_kill_action)
            
            menu.exec(self.table_view.viewport().mapToGlobal(position))

    def kill_selected_process(self):
        self._terminate_process(force=False)
        
    def force_kill_selected_process(self):
        self._terminate_process(force=True)
        
    def _terminate_process(self, force):
        if self.selected_pid is None:
            return
            
        action_name = "Force Kill" if force else "Kill"
        reply = QMessageBox.question(self, f"Confirm {action_name}", 
                                     f"Are you sure you want to {action_name.lower()} PID {self.selected_pid}?",
                                     QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        
        if reply == QMessageBox.StandardButton.Yes:
            try:
                p = psutil.Process(self.selected_pid)
                if force:
                    p.kill()
                else:
                    p.terminate()
                # Give OS a moment before refresh
                QTimer.singleShot(500, self.refresh_data)
            except psutil.AccessDenied:
                QMessageBox.warning(self, "Access Denied", f"You do not have permission to {action_name.lower()} this process. Try running as root.")
            except psutil.NoSuchProcess:
                QMessageBox.warning(self, "Error", "Process no longer exists.")
            except Exception as e:
                QMessageBox.warning(self, "Error", f"Failed to {action_name.lower()} process: {str(e)}")

def main():
    app = QApplication(sys.argv)
    window = ProcessViewer()
    window.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
