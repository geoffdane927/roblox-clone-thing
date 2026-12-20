import sys
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QAction, QColor
from PySide6.QtWidgets import (QApplication,QMainWindow,QWidget,QDockWidget,QTreeWidget,QTreeWidgetItem,
 QFormLayout,QDoubleSpinBox,QCheckBox,QPushButton,QVBoxLayout,QHBoxLayout,QPlainTextEdit,QLabel,
 QFileDialog,QInputDialog,QMessageBox,QToolBar,QSplitter,QLineEdit,QColorDialog,QStatusBar)
from engine.scene import Scene,SceneObject
from engine.project_file import save_project,load_project
from engine.viewport import SceneViewport
from engine.script_runtime import ScriptRunner

class Editor(QMainWindow):
 def __init__(self):
  super().__init__(); self.setWindowTitle("PyStudio — Python Game Editor"); self.resize(1440,900)
  self.scene=Scene(); self.selected=None; self.path=None; self.undo_stack=[]; self.redo_stack=[]; self._loading=False
  self.viewport=SceneViewport(); self.setCentralWidget(self.viewport)
  self.build_toolbar(); self.build_hierarchy(); self.build_properties(); self.build_script_panel()
  self.scene_changed.connect(self.refresh_view); self.script_output.connect(self.log.appendPlainText)\n  self.runner=ScriptRunner(self.scene,self.scene_changed.emit,self.script_output.emit)
  self.setStatusBar(QStatusBar()); self.statusBar().showMessage("Ready — create a Part or Sphere to begin")
  self.add_object("Part")
 def build_toolbar(self):
  bar=QToolBar("Tools"); bar.setMovable(False); self.addToolBar(bar)
  for label,fn in [("New",self.new_project),("Open",self.open_project),("Save",self.save_project),("Part",lambda:self.add_object("Part")),("Sphere",lambda:self.add_object("Sphere")),("Script",lambda:self.add_object("Script")),("Anchor",self.toggle_anchor),("Delete",self.delete_selected),("Undo",self.undo),("Redo",self.redo),("Run",self.run_scripts),("Stop",self.stop_scripts)]:
   a=QAction(label,self); a.triggered.connect(fn); bar.addAction(a)
  bar.addSeparator()
  self.tool_label=QLabel(" Select: click an item in Explorer "); bar.addWidget(self.tool_label)
 def build_hierarchy(self):
  dock=QDockWidget("Explorer",self); dock.setObjectName("Explorer"); self.tree=QTreeWidget(); self.tree.setHeaderLabels(["Name","Class"]); self.tree.itemSelectionChanged.connect(self.on_tree_select); self.tree.setContextMenuPolicy(Qt.CustomContextMenu); self.tree.customContextMenuRequested.connect(self.tree_menu); dock.setWidget(self.tree); self.addDockWidget(Qt.RightDockWidgetArea,dock)
 def build_properties(self):
  dock=QDockWidget("Properties",self); dock.setObjectName("Properties"); w=QWidget(); self.form=QFormLayout(w); self.fields={}
  for key in ("name","x","y","z","rx","ry","rz","sx","sy","sz","mass","gravity_scale","friction","restitution","transparency"):
   if key=="name": widget=QLineEdit(); widget.editingFinished.connect(self.apply_properties)
   else:
    widget=QDoubleSpinBox(); widget.setRange(-100000,100000); widget.setDecimals(3); widget.setSingleStep(.1); widget.editingFinished.connect(self.apply_properties)
   self.fields[key]=widget; self.form.addRow(key.replace("_"," ").title(),widget)
  for key in ("anchored","can_collide","enabled"):
   widget=QCheckBox(); widget.stateChanged.connect(self.apply_properties); self.fields[key]=widget; self.form.addRow(key.replace("_"," ").title(),widget)
  self.color_button=QPushButton("Choose color…"); self.color_button.clicked.connect(self.choose_color); self.form.addRow("Color",self.color_button)
  dock.setWidget(w); self.addDockWidget(Qt.LeftDockWidgetArea,dock)
 def build_script_panel(self):
  dock=QDockWidget("Script Editor / Output",self); dock.setObjectName("ScriptEditor"); w=QWidget(); layout=QVBoxLayout(w)
  self.script=QPlainTextEdit(); self.script.setPlaceholderText("Select a Script in Explorer to edit its Python code. Its parent object is available as Main.")
  self.script.textChanged.connect(self.apply_script); layout.addWidget(self.script)
  self.log=QPlainTextEdit(); self.log.setReadOnly(True); self.log.setMaximumHeight(130); self.log.setPlaceholderText("Output and script errors…"); layout.addWidget(self.log)
  dock.setWidget(w); self.addDockWidget(Qt.BottomDockWidgetArea,dock)
 def snapshot(self):
  import copy; self.undo_stack.append(copy.deepcopy(self.scene.to_dict())); self.undo_stack=self.undo_stack[-80:]; self.redo_stack.clear()
 def add_object(self,kind):
  self.snapshot(); parent=self.selected if self.selected and self.scene.objects[self.selected].kind!="Script" else self.scene.root_id
  obj=SceneObject(name={"Part":"Part","Sphere":"Sphere","Script":"Script"}[kind],kind=kind)
  if kind=="Script": obj.script="# Parent object is available directly as Main.\n# Example: Main.Color = (1, 0.3, 0.2)\n\ndef update(dt):\n    pass\n"
  self.scene.add(obj,parent); self.refresh_all(); self.select(obj.id)
 def refresh_all(self):
  self._loading=True; self.tree.clear(); root=self.scene.objects[self.scene.root_id]; rootitem=QTreeWidgetItem([root.name,root.kind]); rootitem.setData(0,Qt.UserRole,root.id); self.tree.addTopLevelItem(rootitem)
  def add(parent_item,parent_id):
   for obj in self.scene.children(parent_id):
    item=QTreeWidgetItem([obj.name,obj.kind]); item.setData(0,Qt.UserRole,obj.id); parent_item.addChild(item); add(item,obj.id)
  add(rootitem,root.id); rootitem.setExpanded(True); self._loading=False
  self.refresh_view(); self.update_properties()
 def refresh_view(self):
  self.viewport.rebuild(self.scene)
 def select(self,oid):
  self.selected=oid; self.viewport.select(oid); self.update_properties(); self.load_script()
  items=self.tree.findItems("",Qt.MatchContains|Qt.MatchRecursive,0)
  for item in items:
   if item.data(0,Qt.UserRole)==oid: self.tree.setCurrentItem(item); break
 def on_tree_select(self):
  if self._loading:return
  item=self.tree.currentItem()
  if item:self.selected=item.data(0,Qt.UserRole); self.viewport.select(self.selected); self.update_properties(); self.load_script()
 def update_properties(self):
  obj=self.scene.objects.get(self.selected)
  for k,w in self.fields.items():
   w.blockSignals(True); w.setEnabled(bool(obj) and obj.kind!="Workspace")
   if obj:
    values={"name":obj.name,"x":obj.position[0],"y":obj.position[1],"z":obj.position[2],"rx":obj.rotation[0],"ry":obj.rotation[1],"rz":obj.rotation[2],"sx":obj.size[0],"sy":obj.size[1],"sz":obj.size[2],"mass":obj.mass,"gravity_scale":obj.gravity_scale,"friction":obj.friction,"restitution":obj.restitution,"transparency":obj.transparency,"anchored":obj.anchored,"can_collide":obj.can_collide,"enabled":obj.enabled}
    if k in values:
     if k=="name":w.setText(str(values[k]))
     elif k in ("anchored","can_collide","enabled"):w.setChecked(values[k])
     else:w.setValue(values[k])
   w.blockSignals(False)
  self.color_button.setEnabled(bool(obj) and obj.kind!="Workspace")
  self.color_button.setText("Choose color…" if not obj else "Color: "+", ".join(f"{v:.2f}" for v in obj.color))
 def apply_properties(self,*_):
  obj=self.scene.objects.get(self.selected)
  if not obj or self._loading:return
  self.snapshot()
  obj.name=self.fields["name"].text() or obj.name
  obj.position=[self.fields[k].value() for k in ("x","y","z")]; obj.rotation=[self.fields[k].value() for k in ("rx","ry","rz")]
  obj.size=[max(.02,self.fields[k].value()) for k in ("sx","sy","sz")]
  for k in ("mass","gravity_scale","friction","restitution","transparency"):setattr(obj,k,self.fields[k].value())
  for k in ("anchored","can_collide","enabled"):setattr(obj,k,self.fields[k].isChecked())
  self.refresh_all()
 def choose_color(self):
  obj=self.scene.objects.get(self.selected)
  if not obj:return
  c=QColorDialog.getColor(QColor.fromRgbF(*obj.color),self)
  if c.isValid():self.snapshot();obj.color=[c.redF(),c.greenF(),c.blueF()];self.refresh_all();self.update_properties()
 def toggle_anchor(self):
  obj=self.scene.objects.get(self.selected)
  if obj:self.snapshot();obj.anchored=not obj.anchored;self.update_properties()
 def delete_selected(self):
  if not self.selected or self.selected==self.scene.root_id:return
  self.snapshot();self.scene.remove(self.selected);self.selected=self.scene.root_id;self.refresh_all();self.select(self.selected)
 def tree_menu(self,pos):
  item=self.tree.itemAt(pos)
  if item:self.select(item.data(0,Qt.UserRole))
  self.add_object("Script")
 def load_script(self):
  obj=self.scene.objects.get(self.selected); self.script.blockSignals(True); self.script.setPlainText(obj.script if obj and obj.kind=="Script" else ""); self.script.setReadOnly(not(obj and obj.kind=="Script")); self.script.blockSignals(False)
 def apply_script(self):
  obj=self.scene.objects.get(self.selected)
  if obj and obj.kind=="Script":obj.script=self.script.toPlainText()
 def run_scripts(self):
  self.log.clear(); self.runner.run(); self.statusBar().showMessage("Scripts running")
 def stop_scripts(self):
  self.runner.stop(); self.statusBar().showMessage("Stop requested")
 def save_project(self):
  if not self.path:self.path=QFileDialog.getSaveFileName(self,"Save project","","PyStudio Project (*.rbxpy)")[0]
  if self.path:
   try:save_project(self.path,self.scene);self.statusBar().showMessage("Saved "+self.path)
   except Exception as e:QMessageBox.critical(self,"Save failed",str(e))
 def open_project(self):
  path=QFileDialog.getOpenFileName(self,"Open project","","PyStudio Project (*.rbxpy)")[0]
  if path:
   try:self.runner.stop();self.scene=load_project(path);self.path=path;self.selected=self.scene.root_id;self.refresh_all();self.select(self.selected)
   except Exception as e:QMessageBox.critical(self,"Open failed",str(e))
 def new_project(self):
  self.runner.stop();self.scene=Scene();self.path=None;self.selected=self.scene.root_id;self.refresh_all()
 def undo(self):
  if not self.undo_stack:return
  import copy;self.redo_stack.append(copy.deepcopy(self.scene.to_dict()));self.scene=Scene.from_dict(self.undo_stack.pop());self.refresh_all()
 def redo(self):
  if not self.redo_stack:return
  import copy;self.undo_stack.append(copy.deepcopy(self.scene.to_dict()));self.scene=Scene.from_dict(self.redo_stack.pop());self.refresh_all()

if __name__=="__main__":
 app=QApplication(sys.argv); app.setStyle("Fusion"); editor=Editor(); editor.show(); sys.exit(app.exec())
