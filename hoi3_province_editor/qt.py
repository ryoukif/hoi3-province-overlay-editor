"""Use the same Qt API in source installations and the standalone Windows build."""
from importlib.util import find_spec

if find_spec("PyQt6") is not None:
    from PyQt6 import QtCore, QtGui, QtWidgets
    from PyQt6.QtCore import pyqtSignal as Signal
else:
    from PySide6 import QtCore, QtGui, QtWidgets
    from PySide6.QtCore import Signal


def __getattr__(name):
    # Only the test suite and the optional map write check need QtTest.
    if name == "QTest":
        if QtCore.__name__.startswith("PyQt6."):
            from PyQt6.QtTest import QTest
        else:
            from PySide6.QtTest import QTest
        return QTest
    raise AttributeError(name)


QAbstractTableModel = QtCore.QAbstractTableModel
QItemSelectionModel = QtCore.QItemSelectionModel
QLibraryInfo = QtCore.QLibraryInfo
QModelIndex = QtCore.QModelIndex
QPoint = QtCore.QPoint
QPointF = QtCore.QPointF
QRectF = QtCore.QRectF
QSettings = QtCore.QSettings
QSignalBlocker = QtCore.QSignalBlocker
QSortFilterProxyModel = QtCore.QSortFilterProxyModel
QTranslator = QtCore.QTranslator
Qt = QtCore.Qt

QAction = QtGui.QAction
QActionGroup = QtGui.QActionGroup
QColor = QtGui.QColor
QIcon = QtGui.QIcon
QImage = QtGui.QImage
QPainter = QtGui.QPainter
QPen = QtGui.QPen
QUndoCommand = QtGui.QUndoCommand
QUndoStack = QtGui.QUndoStack

QAbstractItemView = QtWidgets.QAbstractItemView
QApplication = QtWidgets.QApplication
QComboBox = QtWidgets.QComboBox
QDialog = QtWidgets.QDialog
QFileDialog = QtWidgets.QFileDialog
QGridLayout = QtWidgets.QGridLayout
QHBoxLayout = QtWidgets.QHBoxLayout
QHeaderView = QtWidgets.QHeaderView
QInputDialog = QtWidgets.QInputDialog
QLabel = QtWidgets.QLabel
QLineEdit = QtWidgets.QLineEdit
QListWidget = QtWidgets.QListWidget
QListWidgetItem = QtWidgets.QListWidgetItem
QMainWindow = QtWidgets.QMainWindow
QMessageBox = QtWidgets.QMessageBox
QProgressDialog = QtWidgets.QProgressDialog
QPushButton = QtWidgets.QPushButton
QScrollArea = QtWidgets.QScrollArea
QSizePolicy = QtWidgets.QSizePolicy
QSpinBox = QtWidgets.QSpinBox
QSplitter = QtWidgets.QSplitter
QStyledItemDelegate = QtWidgets.QStyledItemDelegate
QTabBar = QtWidgets.QTabBar
QTabWidget = QtWidgets.QTabWidget
QTableView = QtWidgets.QTableView
QTableWidget = QtWidgets.QTableWidget
QTableWidgetItem = QtWidgets.QTableWidgetItem
QTextEdit = QtWidgets.QTextEdit
QToolBar = QtWidgets.QToolBar
QToolButton = QtWidgets.QToolButton
QTreeWidget = QtWidgets.QTreeWidget
QTreeWidgetItem = QtWidgets.QTreeWidgetItem
QVBoxLayout = QtWidgets.QVBoxLayout
QWidget = QtWidgets.QWidget
