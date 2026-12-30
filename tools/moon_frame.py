"""PULSE window chrome, embedded by build_moon before packaging."""
from PySide6.QtWidgets import QWidget, QLabel, QPushButton, QHBoxLayout, QVBoxLayout
from PySide6.QtCore import Qt, QEvent


class MoonTitle(QWidget):
    def __init__(self, host):
        super().__init__(host)
        self.host = host
        self.setObjectName('moonHeader')
        row = QHBoxLayout(self)
        row.setContentsMargins(10, 6, 10, 6)
        row.setSpacing(8)
        row.addSpacing(106)
        title = QLabel(host.windowTitle())
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        row.addWidget(title, 1)
        for name, glyph, action in [('Minimise', '−', host.showMinimized),
                                    ('Maximise', '□', self.toggle),
                                    ('Close', '×', host.close)]:
            btn = QPushButton(glyph)
            btn.setObjectName('moon'+name)
            btn.setAccessibleName(name)
            btn.setToolTip(name)
            btn.setFixedSize(30, 30)
            btn.clicked.connect(action)
            row.addWidget(btn)
            if name == 'Maximise':
                self.max_button = btn
        host.installEventFilter(self)

    def toggle(self):
        if self.host.isMaximized():
            self.host.showNormal()
        else:
            self.host.showMaximized()

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Type.WindowStateChange:
            large = self.host.isMaximized()
            label = 'Restore' if large else 'Maximise'
            self.max_button.setText('❐' if large else '□')
            self.max_button.setAccessibleName(label)
            self.max_button.setToolTip(label)
        return False

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.host.windowHandle().startSystemMove()

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.toggle()


class MoonFrame(QWidget):
    def __init__(self, host, content):
        super().__init__(host)
        self.host = host
        host.setWindowFlag(Qt.WindowType.FramelessWindowHint)
        self.setMouseTracking(True)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(5, 5, 5, 5)
        layout.setSpacing(0)
        layout.addWidget(MoonTitle(host))
        layout.addWidget(content, 1)

    def edges(self, point):
        if self.host.isMaximized():
            return None
        e = Qt.Edge
        x = e.LeftEdge if point.x()<5 else e.RightEdge if point.x()>=self.width()-5 else None
        y = e.TopEdge if point.y()<5 else e.BottomEdge if point.y()>=self.height()-5 else None
        return x|y if x and y else x or y

    def mouseMoveEvent(self, event):
        edge = self.edges(event.pos())
        c, e = Qt.CursorShape, Qt.Edge
        if edge in (e.LeftEdge,e.RightEdge):
            self.setCursor(c.SizeHorCursor)
        elif edge in (e.TopEdge,e.BottomEdge):
            self.setCursor(c.SizeVerCursor)
        elif edge:
            self.setCursor(c.SizeFDiagCursor if edge in (e.TopEdge|e.LeftEdge,e.BottomEdge|e.RightEdge) else c.SizeBDiagCursor)
        else:
            self.unsetCursor()

    def leaveEvent(self, event):
        self.unsetCursor()

    def mousePressEvent(self, event):
        edge = self.edges(event.pos())
        if edge and event.button()==Qt.MouseButton.LeftButton:
            self.host.windowHandle().startSystemResize(edge)
