# Process Viewer (ps-view) - Implementation Plan

## Application Overview
The application will be a lightweight, standalone Python desktop utility for Fedora Linux. It will provide a graphical interface to view, filter, and manage running system processes. This fulfills the requirement of being a single-process application without a separate backend and frontend architecture.

## Technology Stack
- **Language**: Python 3 (Standard on Fedora)
- **System Information Library**: `psutil`. This is the Python standard for retrieving information on running processes and system utilization. It provides cross-platform support but integrates perfectly with Linux `/proc` to gather rich and highly detailed process metrics.
- **GUI Framework**: `PyQt6`. It provides robust widgets (like `QTableView` combined with custom models for highly efficient data handling) and is ideal for building quick, responsive desktop applications capable of displaying thousands of rows without performance and memory issues. 

## Functional Requirements & Implementation Details

### 1. Process List & Details
*   **Implementation**: A `QTableView` linked to a custom `QAbstractTableModel`. This ensures efficient rendering and smooth scrolling even with thousands of concurrent processes. 
*   **Data Retrieval**: A timer (`QTimer`) will continuously poll `psutil.process_iter()` every 1-3 seconds to keep the process list updated. 
*   **Columns**: The table will display key metrics as top-level columns: `PID`, `Name`, `User`, `CPU %`, `Memory %`, and `Status`.
*   **Detailed View**: When a user selects a specific row, a detail pane located at the bottom (or side) of the application will display all available OS information for that process, including:
    *   Full Command Line execution string (`cmdline`)
    *   Creation Time
    *   Number of Threads
    *   Open Files (`p.open_files()`)
    *   Network Connections (`p.connections()`)
    *   Current Working Directory

### 2. Search and Filtering
*   **Implementation**: A text input box (`QLineEdit`) placed at the top of the UI.
*   **Behavior**: A `QSortFilterProxyModel` will be applied over the process data model. As the user types into the input box, this proxy model will instantly filter the visible rows if the search string matches the process `Name`, `PID`, `User`, or `Command Line`.

### 3. Kill Process Functionality
*   **Implementation**: A "Kill Process" button, alongside a right-click context menu attached to the table.
*   **Behavior**: When triggered, it will use `psutil` to gracefully terminate the process: `psutil.Process(pid).terminate()` which corresponds to a `SIGTERM` signal. Providing a "Force Kill" fallback option using `.kill()` (`SIGKILL`) could also be added.
*   **Security/Permissions Context**: The application will elegantly handle `psutil.AccessDenied` exceptions, which will happen when attempting to query deep details or kill processes owned by `root` (or other users) while running as a standard user. If the user requires killing administrative processes, they will simply invoke the python script with `sudo`.

### 4. Single Application Structure
*   **Implementation**: The entire application will reside in a single Python package (e.g., `main.py`). The script will initialize the fetch routines and the PyQt Application loop sequentially. This neatly achieves the "not a separate frontend/backend" constraint, providing all features in a single local process.

## Suggested Development Steps
1.  **Environment Setup**: Create a `requirements.txt` containing `psutil` and `PyQt6`. Set up a virtual environment or install dependencies.
2.  **Data Layer Skeleton**: Write a `ProcessFetcher` module to query `psutil` safely and format the raw data into a cacheable Python list of dicts.
3.  **UI Layout Definition**: Design the window layout (header containing search bar, central area containing the table, footer containing the details view).
4.  **Model Implementation**: Implement the PyQt Table Model and Filter Proxy for rendering data.
5.  **Interactivity**: Wire up signals for filtering, process selection, and the termination function.
6.  **Polling Timer**: Implement auto-refresh logic that updates statistics without overriding user selection.
