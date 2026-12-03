"""Local GIF library: browse scanned resources with one live preview at a time."""
from pathlib import Path
from PyQt6.QtCore import Qt,QSize
from PyQt6.QtGui import QIcon,QImageReader,QMovie,QPixmap
from PyQt6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QComboBox,QPushButton,
                            QLabel,QListWidget,QListWidgetItem,QAbstractItemView)


class AssetGallery(QDialog):
    def __init__(self,index,cfg,parent=None,character='xiaobai'):
        super().__init__(parent)
        from .panels import apply_theme,ACTION_CN
        self.index=index;self.action_names=ACTION_CN;self.movie=None
        self.setWindowTitle('小狗 GIF 图片库');self.resize(980,650)
        root=QVBoxLayout(self);filters=QHBoxLayout();root.addLayout(filters)
        self.character=QComboBox()
        for title,key in index.char_display_pairs():
            if key!='bongo':self.character.addItem(title,key)
        self.character.setCurrentIndex(max(0,self.character.findData(character)))
        filters.addWidget(self.character);self.action=QComboBox();filters.addWidget(self.action)
        refresh=QPushButton('刷新图片库');refresh.clicked.connect(self.refresh);filters.addWidget(refresh)
        self.count=QLabel();filters.addWidget(self.count,1)
        body=QHBoxLayout();root.addLayout(body,1)
        self.grid=QListWidget();self.grid.setViewMode(QListWidget.ViewMode.IconMode)
        self.grid.setResizeMode(QListWidget.ResizeMode.Adjust);self.grid.setMovement(QListWidget.Movement.Static)
        self.grid.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.grid.setIconSize(QSize(112,90));self.grid.setGridSize(QSize(140,124));self.grid.setWordWrap(True)
        body.addWidget(self.grid,3);side=QVBoxLayout();body.addLayout(side,2)
        self.preview=QLabel('选择 GIF 预览');self.preview.setMinimumSize(280,270)
        self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter);side.addWidget(self.preview,1)
        self.details=QLabel();self.details.setWordWrap(True);side.addWidget(self.details)
        note=QLabel('浏览图片不会切换桌宠。单狗日常只用自己的素材；抱起、画圈和追逐可出现双狗。')
        note.setWordWrap(True);root.addWidget(note)
        self.character.currentIndexChanged.connect(self._actions)
        self.action.currentIndexChanged.connect(self._populate)
        self.grid.currentItemChanged.connect(self._select)
        self.finished.connect(self._stop)
        apply_theme(self,cfg);self._actions()

    def refresh(self):
        self.index.refresh();self._actions()

    def _actions(self):
        previous=self.action.currentData();self.action.blockSignals(True);self.action.clear()
        self.action.addItem('全部动作','')
        rows=self.index.catalog(self.character.currentData())
        for action in sorted({r['action'] for r in rows}):
            self.action.addItem(self.action_names.get(action,action),action)
        self.action.setCurrentIndex(max(0,self.action.findData(previous)))
        self.action.blockSignals(False);self._populate()

    def _populate(self):
        self._stop();self.grid.clear();self.preview.clear();self.details.clear()
        rows=self.index.catalog(self.character.currentData());action=self.action.currentData()
        selected=[r for r in rows if not action or r['action']==action]
        self.count.setText(f'{len(selected)} / {len(rows)} 张 GIF')
        for row in selected:
            reader=QImageReader(row['path'])
            reader.setScaledSize(reader.size().scaled(QSize(112,90),Qt.AspectRatioMode.KeepAspectRatio))
            image=reader.read();item=QListWidgetItem(QIcon(QPixmap.fromImage(image)),Path(row['path']).stem)
            item.setData(Qt.ItemDataRole.UserRole,row);item.setToolTip(row['path']);self.grid.addItem(item)
        if selected:self.grid.setCurrentRow(0)

    def _select(self,item,previous=None):
        self._stop()
        if item is None:return
        row=item.data(Qt.ItemDataRole.UserRole);self.movie=QMovie(row['path'],parent=self)
        self.movie.jumpToFrame(0);size=self.movie.currentImage().size()
        size.scale(QSize(310,300),Qt.AspectRatioMode.KeepAspectRatio);self.movie.setScaledSize(size)
        self.preview.setMovie(self.movie);self.movie.start()
        self.details.setText(f"{Path(row['path']).name}\n{self.action_names.get(row['action'],row['action'])}")

    def _stop(self,*args):
        if self.movie is not None:
            self.movie.stop();self.preview.clear();self.movie.deleteLater();self.movie=None
