"""Palette scoped to the main workspace, leaving native dialogs alone."""

EDITOR_STYLE = """
#editor { background: #101923; }
QWidget { color: #e3ebf2; }
QToolBar { border: none; background: transparent; spacing: 3px; }
QToolBar::separator { width: 1px; margin: 5px 4px; background: #384b5c; }
QToolButton {
    background: #1d2b39; padding: 5px 9px; border: 1px solid #334758; border-radius: 4px;
}
QToolButton:disabled { color: #8b9aaa; background: #172330; border-color: #263746; }
QToolButton:hover { background: #304657; }
QToolButton:checked, QToolButton#saveButton:enabled {
    color: #092721; background: #63d8c4; border-color: #63d8c4;
}
QToolButton:focus, QComboBox:focus, QLineEdit:focus { border-color: #64dbc6; }
QLineEdit, QComboBox {
    padding: 5px 7px; background: #1a2836; border: 1px solid #364a5e; border-radius: 4px;
    selection-background-color: #195974; selection-color: white;
}
QComboBox QAbstractItemView { background: #1a2836; selection-background-color: #225876; }
QTableView, QTreeWidget, QListWidget {
    background: #15212e; alternate-background-color: #192836; border: none;
    selection-background-color: #225876; selection-color: white;
}
QTableView { gridline-color: #253747; }
QTableWidget::item { border-bottom: 1px solid #243545; padding: 0px 4px; }
QTableView::item:selected { background: #225876; color: white; }
QTableView QLineEdit { padding: 0px 3px; border-radius: 0px; }
QHeaderView { background: #233649; }
QHeaderView::section {
    background: #233649; color: #d3e2ec; font-weight: bold;
    border: none; border-right: 1px solid #32495e; padding: 5px 2px;
}
QHeaderView::section:hover { background: #304c63; }
QSplitter::handle { background: #101923; width: 8px; }
QSplitter::handle:hover { background: #457a88; }
#details { background: #192735; border-radius: 5px; }
#provinceTitle { font-size: 15pt; font-weight: bold; color: #f0fafb; }
#source, #project, #legend { color: #acbfce; }
#totals { color: #c1e8e2; }
QTabWidget::pane { border: none; }
QTabBar::tab { background: #192735; padding: 7px 9px; color: #b6c8d6; border-bottom: 2px solid #324656; }
QTabBar::tab:selected { color: #6ce2cc; border-bottom-color: #6ce2cc; }
QTreeWidget::item, QListWidget::item { padding: 6px; }
"""
