import sys,time,copy,traceback,math
from PySide6.QtCore import Qt,Signal,QTimer,QEvent
from PySide6.QtGui import QAction,QColor
from PySide6.QtWidgets import *
from engine.scene import Scene,SceneObject,uid
from engine.project_file import save_project,load_project
from engine.viewport import SceneViewport
from engine.script_runtime import ScriptRunner,ObjectProxy,Vector3
from engine.physics import PhysicsWorld
from engine.camera import camera_forward,camera_right

class Editor(QMainWindow):
 scene_changed=Signal()
 script_output=Signal(str)
 item_equip_requested=Signal(str)
 def __init__(self):
  super().__init__();self.setWindowTitle("PyStudio — Python Game Studio");self.resize(1500,940)
  self.scene=Scene();self.selected=None;self.path=None;self.undo_stack=[];self.redo_stack=[];self.playing=False;self.keys=set();self.last_tick=time.monotonic();self._loading=False;self._script_edit_snapshot=False;self.spawn_default_ground=False;self.held_item_id=None;self.held_item_restore=None
  self.viewport=SceneViewport();self.viewport.object_clicked.connect(self.on_viewport_clicked);self.viewport.global_clicked.connect(self.on_viewport_global_clicked);self.setCentralWidget(self.viewport)
  self.build_toolbar();self.build_explorer();self.build_properties();self.build_scripts();self.build_test_menu()
  self.scene_changed.connect(self.refresh_view);self.script_output.connect(self.write_log)
  self.runner=ScriptRunner(self.scene,self.scene_changed.emit,self.script_output.emit)
  self.runner.equip_item_callback=self.item_equip_requested.emit
  self.item_equip_requested.connect(self.equip_item_by_id)
  QApplication.instance().installEventFilter(self)
  self.timer=QTimer(self);self.timer.timeout.connect(self.tick);self.graphics_settings={"render_distance":250,"lighting":True,"fps":60};self.viewport.set_graphics_settings(self.graphics_settings)
  self.setStatusBar(QStatusBar());self.add_object("Part")
  self.statusBar().showMessage("Edit mode — create a scene, then press Test")
 def build_test_menu(self):
  self.test_menu=self.menuBar().addMenu("Test")
  self.graphics_action=QAction("Graphics Settings…",self);self.graphics_action.setShortcut(Qt.Key_F1);self.graphics_action.triggered.connect(self.show_graphics_settings);self.test_menu.addAction(self.graphics_action)
  self.ground_action=QAction("Spawn default ground on Play",self);self.ground_action.setCheckable(True);self.ground_action.setChecked(False);self.ground_action.toggled.connect(self.set_default_ground);self.test_menu.addAction(self.ground_action)
  self.load_game_action=QAction("Load Game from File…",self);self.load_game_action.triggered.connect(self.load_game_file);self.test_menu.addAction(self.load_game_action)
  self.test_menu.addSeparator();self.menu_stop_action=QAction("Stop Test",self);self.menu_stop_action.triggered.connect(self.stop_test);self.test_menu.addAction(self.menu_stop_action)
  self.graphics_action.setEnabled(False)
  self.menu_stop_action.setEnabled(False)

 def set_default_ground(self,enabled):
  self.spawn_default_ground=bool(enabled)

 def on_viewport_clicked(self,object_id):
  if not self.playing:return
  obj=self.scene.objects.get(object_id)
  if obj is not None and obj.kind in ("Part","Sphere","SpawnLocation") and obj.enabled:
   self.runner.dispatch("Clicked",object_id)
   if self.held_item_id is None and obj.is_item:self.pickup_item(obj.id)

 def on_viewport_global_clicked(self):
  if not self.playing:return
  self.runner.dispatch("GlobalClicked",None)
  if self.held_item_id is not None:
   held=self.scene.objects.get(self.held_item_id)
   if held is not None:self.runner.dispatch("Used",held.id)

 def pickup_item(self,object_id):
  if not self.playing or self.held_item_id is not None:return False
  obj=self.scene.objects.get(object_id)
  if obj is None or not obj.is_item or obj.kind not in ("Part","Sphere","SpawnLocation"):return False
  self.held_item_id=object_id;self.held_item_restore=(obj.anchored,obj.can_collide)
  obj.anchored=True;obj.can_collide=False
  self.statusBar().showMessage("Holding "+obj.name+" — click to use, Q to drop")
  return True

 def equip_item_by_id(self,object_id):
  if not self.playing:return False
  return self.pickup_item(object_id)

 def drop_held_item(self):
  if not self.playing or self.held_item_id is None:return False
  obj=self.scene.objects.get(self.held_item_id);player=self.scene.objects.get(getattr(self,"player_id",None))
  if obj is not None and player is not None:
   direction=camera_forward(self.camera_yaw,self.camera_pitch)
   obj.position=[player.position[i]+(1.15 if i==1 else 0.)+direction[i]*1.5 for i in range(3)]
   # A mesh's local -Z axis needs the opposite Y rotation to face camera_forward.
   obj.rotation=[self.camera_pitch,-self.camera_yaw,0.]
   if self.held_item_restore is not None:obj.anchored,obj.can_collide=self.held_item_restore
   if not obj.anchored:
    self.physics.velocity[obj.id]=self.physics.velocity.get(player.id,[0.,0.,0.])[:]
    self.physics._reported_velocity[obj.id]=self.physics.velocity[obj.id][:]
    self.physics.previous_position[obj.id]=obj.position[:];self.physics.last_position[obj.id]=obj.position[:]
  self.held_item_id=None;self.held_item_restore=None;self.statusBar().showMessage("Item dropped")
  return True

 def show_graphics_settings(self):
  if not self.playing:return
  self.viewport.release_mouse_capture()
  dialog=QDialog(self);dialog.setWindowTitle("Test Graphics Settings");dialog.setModal(True)
  form=QFormLayout(dialog)
  distance=QSpinBox();distance.setRange(25,2000);distance.setSingleStep(25);distance.setSuffix(" studs");distance.setValue(self.graphics_settings["render_distance"])
  lighting=QCheckBox("Enable shaded lighting");lighting.setChecked(self.graphics_settings["lighting"])
  antialias=QCheckBox("Anti-aliasing (MSAA)");antialias.setChecked(self.graphics_settings.get("anti_aliasing",True))
  quality=QComboBox();quality.addItems(["Low","Medium","High","Ultra"]);quality.setCurrentText(self.graphics_settings.get("quality","High"))
  fps=QComboBox();fps.addItems(["30","60","120"]);fps.setCurrentText(str(self.graphics_settings["fps"]))
  form.addRow("Render distance",distance);form.addRow("Lighting",lighting);form.addRow("Edge smoothing",antialias);form.addRow("Geometry quality",quality);form.addRow("Frame-rate cap",fps)
  buttons=QDialogButtonBox(QDialogButtonBox.Apply|QDialogButtonBox.Cancel)
  buttons.button(QDialogButtonBox.Apply).clicked.connect(dialog.accept);buttons.rejected.connect(dialog.reject);form.addRow(buttons)
  if dialog.exec()!=QDialog.Accepted:return
  self.apply_graphics_settings({"render_distance":distance.value(),"lighting":lighting.isChecked(),"anti_aliasing":antialias.isChecked(),"quality":quality.currentText(),"fps":int(fps.currentText())})
  self.statusBar().showMessage("Graphics settings applied")

 def apply_graphics_settings(self,settings):
  if not isinstance(settings,dict):settings={}
  try:distance=int(settings.get("render_distance",250))
  except (AttributeError,TypeError,ValueError,OverflowError):distance=250
  try:fps=int(settings.get("fps",60))
  except (AttributeError,TypeError,ValueError,OverflowError):fps=60
  if fps not in (30,60,120):fps=60
  quality=str(settings.get("quality","High")).title()
  if quality not in ("Low","Medium","High","Ultra"):quality="High"
  self.graphics_settings={"render_distance":max(25,min(2000,distance)),"lighting":bool(settings.get("lighting",True)),"anti_aliasing":bool(settings.get("anti_aliasing",True)),"quality":quality,"fps":fps}
  self.viewport.set_graphics_settings(self.graphics_settings)
  self.timer.setInterval(max(1,round(1000/fps)))

 def load_game_file(self):
  path=QFileDialog.getOpenFileName(self,"Load game file","","PyStudio Game (*.rbxpy);;All files (*)")[0]
  if not path:return
  try:
   if self.playing:self.stop_test()
   loaded=load_project(path)
   self.scene=loaded;self.path=path;self.undo_stack.clear();self.redo_stack.clear();self.selected=self.scene.root_id
   self.refresh_all();self.start_test()
  except Exception as exc:
   QMessageBox.critical(self,"Game load failed",str(exc))

 def build_toolbar(self):
  bar=QToolBar("Studio");bar.setMovable(False);self.addToolBar(bar)
  actions=[("New",self.new_project),("Open",self.open_project),("Save",self.save_project),("Part",lambda:self.add_object("Part")),("Sphere",lambda:self.add_object("Sphere")),("Spawn",lambda:self.add_object("SpawnLocation")),("Script",lambda:self.add_object("Script")),("Joint / Rope…",self.add_constraint_dialog),("Duplicate",self.duplicate_selected),("Anchor",self.toggle_anchor),("Delete",self.delete_selected),("Run Script",self.run_selected_script),("Undo",self.undo),("Redo",self.redo)]
  for label,fn in actions:
   a=QAction(label,self);a.triggered.connect(fn);bar.addAction(a)
  bar.addSeparator();self.test_action=QAction("▶ Test",self);self.test_action.triggered.connect(self.toggle_test);bar.addAction(self.test_action)
  self.stop_action=QAction("■ Stop",self);self.stop_action.triggered.connect(self.stop_test);self.stop_action.setEnabled(False);bar.addAction(self.stop_action)
 def build_explorer(self):
  dock=QDockWidget("Explorer",self);self.tree=QTreeWidget();self.tree.setHeaderLabels(["Name","Class"])
  self.tree.itemSelectionChanged.connect(self.on_tree_select);self.tree.itemDoubleClicked.connect(self.on_tree_double_click)
  self.tree.setContextMenuPolicy(Qt.CustomContextMenu);self.tree.customContextMenuRequested.connect(self.tree_menu);dock.setWidget(self.tree);self.addDockWidget(Qt.RightDockWidgetArea,dock)
 def build_properties(self):
  dock=QDockWidget("Properties",self);w=QWidget();form=QFormLayout(w);self.fields={}
  for k in ("name","x","y","z","rx","ry","rz","sx","sy","sz","mass","gravity_scale","friction","restitution","transparency"):
   if k=="name":v=QLineEdit();v.editingFinished.connect(self.apply_properties)
   else:
    v=QDoubleSpinBox()
    if k=="mass":v.setRange(.001,1e9)
    elif k=="gravity_scale":v.setRange(-1000,1000)
    elif k=="friction":v.setRange(0,1000)
    elif k in ("restitution","transparency"):v.setRange(0,1)
    elif k in ("sx","sy","sz"):v.setRange(.02,1e7)
    else:v.setRange(-1e7,1e7)
    v.setDecimals(3);v.setSingleStep(.1);v.editingFinished.connect(self.apply_properties)
   self.fields[k]=v;form.addRow(k.replace("_"," ").title(),v)
  for k in ("anchored","can_collide","enabled"):
   v=QCheckBox();v.stateChanged.connect(self.apply_properties);self.fields[k]=v;form.addRow(k.replace("_"," ").title(),v)
  self.color_button=QPushButton("Choose color…");self.color_button.clicked.connect(self.choose_color);form.addRow("Color",self.color_button)
  dock.setWidget(w);self.addDockWidget(Qt.LeftDockWidgetArea,dock)
 def build_scripts(self):
  dock=QDockWidget("Script",self);w=QWidget();lay=QVBoxLayout(w)
  row=QHBoxLayout();row.addWidget(QLabel("Run when:"));self.trigger=QComboBox();self.trigger.addItems(["Start","Touched","Clicked","GlobalClicked","Used","Damaged","Died","Spawned","Update","Manual","KeyPressed"]);self.trigger.currentTextChanged.connect(self.apply_trigger);row.addWidget(self.trigger);row.addStretch();lay.addLayout(row)
  self.script=QPlainTextEdit();self.script.setPlaceholderText("Python script. Main is the object this Script is parented to.");self.script.textChanged.connect(self.apply_script);lay.addWidget(self.script)
  self.log=QPlainTextEdit();self.log.setReadOnly(True);self.log.setMaximumHeight(135);self.log.setPlaceholderText("Test output and errors");lay.addWidget(self.log)
  dock.setWidget(w);self.addDockWidget(Qt.BottomDockWidgetArea,dock)
 def write_log(self,s):self.log.appendPlainText(s)
 def snapshot(self):self.undo_stack.append(copy.deepcopy(self.scene.to_dict()));self.undo_stack=self.undo_stack[-60:];self.redo_stack.clear()
 def add_object(self,kind):
  if self.playing:return
  self.snapshot();parent=self.selected if self.selected and self.scene.objects[self.selected].kind not in ("Script","Workspace") else self.scene.root_id
  o=SceneObject(name=kind,kind=kind)
  if parent!=self.scene.root_id:
   anchor=self.scene.objects[parent];o.position=[anchor.position[0]+3,anchor.position[1],anchor.position[2]]
  if kind=="SpawnLocation":o.color=[.2,.8,.35];o.size=[4,.5,4]
  if kind=="Script":o.script="# This Script is parented to its object: Main\n\ndef on_start():\n    print('Started:', Main.Name)\n\ndef on_touch(other):\n    print(Main.Name, 'was touched')\n\ndef on_click():\n    print(Main.Name, 'was clicked')\n\ndef update(dt):\n    pass\n"
  self.scene.add(o,parent);self.refresh_all();self.select(o.id)
 def _physical_objects(self):
  return [o for o in list(self.scene.objects.values()) if o.kind in ("Part","Sphere","SpawnLocation")]

 @staticmethod
 def _world_to_local(rotation,vector):
  x,y,z=[math.radians(v) for v in rotation]
  cx,sx=math.cos(x),math.sin(x);cy,sy=math.cos(y),math.sin(y);cz,sz=math.cos(z),math.sin(z)
  vx,vy,vz=vector
  vx,vy=cz*vx+sz*vy,-sz*vx+cz*vy
  vx,vz=cy*vx-sy*vz,sy*vx+cy*vz
  vy,vz=cx*vy+sx*vz,-sx*vy+cx*vz
  return [vx,vy,vz]

 def add_constraint_dialog(self):
  if self.playing:return
  bodies=self._physical_objects()
  if len(bodies)<2:
   QMessageBox.information(self,"Add joint","Create at least two physical parts before adding a joint or rope.");return
  dialog=QDialog(self);dialog.setWindowTitle("Create Joint / Rope");form=QFormLayout(dialog)
  kind=QComboBox()
  for value,label in [("Hinge","Hinge"),("Motor","Motorized hinge"),("BallSocket","Ball socket"),("Weld","Weld / rigid link"),("Rope","Rope"),("Spring","Spring")]:kind.addItem(label,value)
  first=QComboBox();second=QComboBox()
  for obj in bodies:
   label=f"{obj.name} ({obj.id[:6]})";first.addItem(label,obj.id);second.addItem(label,obj.id)
  if self.selected:
   index=first.findData(self.selected)
   if index>=0:first.setCurrentIndex(index)
  if second.count()>1:second.setCurrentIndex(1 if second.currentIndex()==0 else 0)
  length=QDoubleSpinBox();length.setRange(0,1e7);length.setDecimals(3)
  initial_a=self.scene.objects[first.currentData()];initial_b=self.scene.objects[second.currentData()]
  length.setValue(math.dist(initial_a.position,initial_b.position))
  stiffness=QDoubleSpinBox();stiffness.setRange(0,1e7);stiffness.setDecimals(2);stiffness.setValue(500.)
  damping=QDoubleSpinBox();damping.setRange(0,1e7);damping.setDecimals(2);damping.setValue(10.)
  speed=QDoubleSpinBox();speed.setRange(-3600,3600);speed.setValue(90.)
  torque=QDoubleSpinBox();torque.setRange(0,1e9);torque.setValue(1000.)
  axis=QComboBox()
  axis.addItem("X axis",(1.,0.,0.));axis.addItem("Y axis",(0.,1.,0.));axis.addItem("Z axis",(0.,0.,1.))
  limits=QCheckBox("Enable hinge angle limits")
  lower=QDoubleSpinBox();lower.setRange(-36000,36000);lower.setValue(-90.)
  upper=QDoubleSpinBox();upper.setRange(-36000,36000);upper.setValue(90.)
  motor=QCheckBox("Enable motor drive");motor.setChecked(kind.currentData()=="Motor")
  for label,widget in [("Constraint type",kind),("Part A",first),("Part B",second),("Rope / spring rest length",length),("Spring stiffness",stiffness),("Spring damping",damping),("Motor speed (degrees/sec)",speed),("Maximum motor torque",torque),("Hinge axis",axis),("Angle limits",limits),("Lower angle",lower),("Upper angle",upper),("Motor drive",motor)]:form.addRow(label,widget)
  def update_fields():
   k=kind.currentData()
   length.setEnabled(k in ("Rope","Spring"));stiffness.setEnabled(k=="Spring");damping.setEnabled(k=="Spring")
   speed.setEnabled(k in ("Hinge","Motor"));torque.setEnabled(k in ("Hinge","Motor"));axis.setEnabled(k in ("Hinge","Motor"))
   limits.setEnabled(k in ("Hinge","Motor"));lower.setEnabled(k in ("Hinge","Motor") and limits.isChecked());upper.setEnabled(k in ("Hinge","Motor") and limits.isChecked());motor.setEnabled(k in ("Hinge","Motor"))
  def kind_changed():
   if kind.currentData()=="Motor":motor.setChecked(True)
   elif kind.currentData()=="Hinge":motor.setChecked(False)
   update_fields()
  kind.currentIndexChanged.connect(kind_changed);limits.toggled.connect(update_fields);update_fields()
  buttons=QDialogButtonBox(QDialogButtonBox.Ok|QDialogButtonBox.Cancel);buttons.accepted.connect(dialog.accept);buttons.rejected.connect(dialog.reject);form.addRow(buttons)
  if dialog.exec()!=QDialog.Accepted:return
  aid=first.currentData();bid=second.currentData()
  if aid==bid:
   QMessageBox.warning(self,"Invalid joint","A joint needs two different parts.");return
  a=self.scene.objects[aid];b=self.scene.objects[bid];mid=[(a.position[i]+b.position[i])*.5 for i in range(3)]
  k=kind.currentData()
  obj=SceneObject(name=k,kind=k,connected_to=bid,attachment_a=self._world_to_local(a.rotation,[mid[i]-a.position[i] for i in range(3)]),attachment_b=self._world_to_local(b.rotation,[mid[i]-b.position[i] for i in range(3)]),length=length.value() if k in ("Rope","Spring") else 5.,stiffness=stiffness.value(),damping=damping.value(),motor_speed=speed.value(),max_torque=torque.value(),axis=list(axis.currentData()),limits_enabled=limits.isChecked(),lower_limit=lower.value(),upper_limit=upper.value(),motor_enabled=motor.isChecked())
  self.snapshot();self.scene.add(obj,aid);self.refresh_all();self.select(obj.id)

 def edit_constraint(self,oid):
  if self.playing:return
  obj=self.scene.objects.get(oid)
  if obj is None or obj.kind not in ("Hinge","Motor","BallSocket","Weld","Rope","Spring"):return
  dialog=QDialog(self);dialog.setWindowTitle("Configure "+obj.name);form=QFormLayout(dialog)
  kind=QComboBox()
  for value,label in [("Hinge","Hinge"),("Motor","Motorized hinge"),("BallSocket","Ball socket"),("Weld","Weld / rigid link"),("Rope","Rope"),("Spring","Spring")]:kind.addItem(label,value)
  kind.setCurrentIndex(max(0,kind.findData(obj.kind)))
  target=QComboBox()
  for body in self._physical_objects():
   if body.id!=obj.parent_id:target.addItem(f"{body.name} ({body.id[:6]})",body.id)
  target.setCurrentIndex(max(0,target.findData(obj.connected_to)))
  length=QDoubleSpinBox();length.setRange(0,1e7);length.setDecimals(3);length.setValue(obj.length)
  stiffness=QDoubleSpinBox();stiffness.setRange(0,1e7);stiffness.setDecimals(2);stiffness.setValue(obj.stiffness)
  damping=QDoubleSpinBox();damping.setRange(0,1e7);damping.setDecimals(2);damping.setValue(obj.damping)
  speed=QDoubleSpinBox();speed.setRange(-3600,3600);speed.setValue(obj.motor_speed)
  torque=QDoubleSpinBox();torque.setRange(0,1e9);torque.setValue(obj.max_torque)
  axis=QComboBox()
  for label,value in [("X axis",(1.,0.,0.)),("Y axis",(0.,1.,0.)),("Z axis",(0.,0.,1.))]:axis.addItem(label,value)
  best=max(range(3),key=lambda i:abs(obj.axis[i]));axis.setCurrentIndex(best)
  limits=QCheckBox("Enable hinge angle limits");limits.setChecked(obj.limits_enabled)
  lower=QDoubleSpinBox();lower.setRange(-36000,36000);lower.setValue(obj.lower_limit)
  upper=QDoubleSpinBox();upper.setRange(-36000,36000);upper.setValue(obj.upper_limit)
  motor=QCheckBox("Enable motor drive");motor.setChecked(obj.motor_enabled)
  for label,widget in [("Constraint type",kind),("Connected part",target),("Rope / spring rest length",length),("Spring stiffness",stiffness),("Spring damping",damping),("Motor speed (degrees/sec)",speed),("Maximum motor torque",torque),("Hinge axis",axis),("Angle limits",limits),("Lower angle",lower),("Upper angle",upper),("Motor drive",motor)]:form.addRow(label,widget)
  def update_fields():
   k=kind.currentData();length.setEnabled(k in ("Rope","Spring"));stiffness.setEnabled(k=="Spring");damping.setEnabled(k=="Spring")
   speed.setEnabled(k in ("Hinge","Motor"));torque.setEnabled(k in ("Hinge","Motor"));axis.setEnabled(k in ("Hinge","Motor"))
   limits.setEnabled(k in ("Hinge","Motor"));lower.setEnabled(k in ("Hinge","Motor") and limits.isChecked());upper.setEnabled(k in ("Hinge","Motor") and limits.isChecked());motor.setEnabled(k in ("Hinge","Motor"))
  def kind_changed():
   if kind.currentData()=="Motor" and not motor.isChecked():motor.setChecked(True)
   elif kind.currentData()=="Hinge":motor.setChecked(False)
   update_fields()
  kind.currentIndexChanged.connect(kind_changed);limits.toggled.connect(update_fields);update_fields()
  buttons=QDialogButtonBox(QDialogButtonBox.Ok|QDialogButtonBox.Cancel);buttons.accepted.connect(dialog.accept);buttons.rejected.connect(dialog.reject);form.addRow(buttons)
  if dialog.exec()!=QDialog.Accepted:return
  bid=target.currentData()
  if not bid or bid==obj.parent_id:
   QMessageBox.warning(self,"Invalid joint","Choose a different connected part.");return
  self.snapshot()
  if bid!=obj.connected_to:
   a=self.scene.objects.get(obj.parent_id);old_b=self.scene.objects.get(obj.connected_to);new_b=self.scene.objects.get(bid)
   if a is not None and new_b is not None:
    pa=[a.position[i]+PhysicsWorld._rotate_offset(a.rotation,obj.attachment_a)[i] for i in range(3)]
    if old_b is not None:pb=[old_b.position[i]+PhysicsWorld._rotate_offset(old_b.rotation,obj.attachment_b)[i] for i in range(3)]
    else:pb=new_b.position[:]
    mid=[(pa[i]+pb[i])*.5 for i in range(3)]
    obj.attachment_a=self._world_to_local(a.rotation,[mid[i]-a.position[i] for i in range(3)])
    obj.attachment_b=self._world_to_local(new_b.rotation,[mid[i]-new_b.position[i] for i in range(3)])
  obj.kind=kind.currentData();obj.name=obj.kind;obj.connected_to=bid
  obj.length=length.value();obj.stiffness=stiffness.value();obj.damping=damping.value();obj.motor_speed=speed.value();obj.max_torque=torque.value();obj.axis=list(axis.currentData());obj.limits_enabled=limits.isChecked();obj.lower_limit=lower.value();obj.upper_limit=upper.value();obj.motor_enabled=motor.isChecked()
  self.refresh_all();self.select(obj.id)

 def duplicate_selected(self):
  if self.playing or not self.selected or self.selected==self.scene.root_id:return
  source=self.scene.objects.get(self.selected)
  if not source:return
  self.snapshot();ids=[source.id]+self.scene.descendants(source.id);mapping={old:uid() for old in ids};created=[]
  for old in ids:
   original=self.scene.objects[old];clone=SceneObject.from_dict(original.to_dict());clone.id=mapping[old]
   clone.parent_id=mapping.get(original.parent_id,original.parent_id)
   if original.kind in ("Hinge","Motor","BallSocket","Weld","Rope","Spring"):clone.connected_to=mapping.get(original.connected_to,original.connected_to)
   if old==source.id:clone.name=(original.name+" Copy")[:256];clone.position=[original.position[0]+2,original.position[1],original.position[2]]
   self.scene.add(clone,clone.parent_id);created.append(clone)
  self.refresh_all();self.select(created[0].id)
 def refresh_all(self):
  self._loading=True;self.tree.clear();root=self.scene.objects[self.scene.root_id]
  ri=QTreeWidgetItem([root.name,root.kind]);ri.setData(0,Qt.UserRole,root.id);self.tree.addTopLevelItem(ri)
  children={}
  for obj in list(self.scene.objects.values()):
   if obj.id!=self.scene.root_id:children.setdefault(obj.parent_id,[]).append(obj)
  stack=[(ri,root.id)]
  while stack:
   parent_item,parent_id=stack.pop()
   rows=[]
   for obj in children.get(parent_id,[]):
    item=QTreeWidgetItem([obj.name,obj.kind]);item.setData(0,Qt.UserRole,obj.id);parent_item.addChild(item);rows.append((item,obj.id))
   stack.extend(reversed(rows))
  ri.setExpanded(True);self._loading=False;self.refresh_view()
  self.select(self.selected if self.selected in self.scene.objects else self.scene.root_id)
 def refresh_view(self):
  self.viewport.rebuild(self.scene)
  stack=[self.tree.topLevelItem(i) for i in range(self.tree.topLevelItemCount())]
  while stack:
   item=stack.pop();oid=item.data(0,Qt.UserRole);obj=self.scene.objects.get(oid)
   if obj is not None:
    item.setText(0,obj.name);item.setText(1,obj.kind)
   stack.extend(item.child(i) for i in range(item.childCount()))
  if self.selected in self.scene.objects:self.update_properties()
  if self.playing and hasattr(self,"physics"):
   self.moving_ids=[o.id for o in list(self.scene.objects.values()) if o.kind in ("Part","Sphere","SpawnLocation") and o.enabled and not o.anchored]
   self.moving_ids.extend(part.id for part,_ in getattr(self,"character_parts",[]))
 def select(self,oid):
  self.selected=oid;self.viewport.select(oid);self.update_properties();self.load_script()
  for it in self.tree.findItems("",Qt.MatchContains|Qt.MatchRecursive,0):
   if it.data(0,Qt.UserRole)==oid:self.tree.setCurrentItem(it);break
 def on_tree_select(self):
  if self._loading:return
  it=self.tree.currentItem()
  if it:self.selected=it.data(0,Qt.UserRole);self.viewport.select(self.selected);self.update_properties();self.load_script()
 def on_tree_double_click(self,item,col):
  oid=item.data(0,Qt.UserRole);obj=self.scene.objects.get(oid)
  if not obj:return
  if self.playing and obj.kind in ("Part","Sphere","SpawnLocation") and obj.enabled:self.runner.dispatch("Clicked",oid)
  elif not self.playing and obj.kind in ("Hinge","Motor","BallSocket","Weld","Rope","Spring"):self.edit_constraint(obj.id)
 def update_properties(self):
  o=self.scene.objects.get(self.selected)
  vals={}
  if o:vals={"name":o.name,"x":o.position[0],"y":o.position[1],"z":o.position[2],"rx":o.rotation[0],"ry":o.rotation[1],"rz":o.rotation[2],"sx":o.size[0],"sy":o.size[1],"sz":o.size[2],"mass":o.mass,"gravity_scale":o.gravity_scale,"friction":o.friction,"restitution":o.restitution,"transparency":o.transparency,"anchored":o.anchored,"can_collide":o.can_collide,"enabled":o.enabled}
  for k,w in self.fields.items():
   w.blockSignals(True)
   editable=bool(o) and o.kind!="Workspace" and not self.playing
   if o and o.kind=="Script" and k not in ("name","enabled"):editable=False
   if o and o.kind in ("Hinge","Motor","BallSocket","Weld","Rope","Spring") and k not in ("name","enabled"):editable=False
   w.setEnabled(editable)
   if k in vals:
    if k=="name":w.setText(vals[k])
    elif k in ("anchored","can_collide","enabled"):w.setChecked(vals[k])
    else:w.setValue(vals[k])
   w.blockSignals(False)
  self.color_button.setEnabled(bool(o) and o.kind in ("Part","Sphere","SpawnLocation") and not self.playing)
  if o:self.color_button.setText("Color: "+", ".join(f"{x:.2f}" for x in o.color))
 def apply_properties(self,*_):
  o=self.scene.objects.get(self.selected)
  if not o or self._loading or self.playing:return
  name=self.fields["name"].text().strip()[:256] or o.name
  position=[self.fields[k].value() for k in ("x","y","z")]
  rotation=[self.fields[k].value() for k in ("rx","ry","rz")]
  size=[max(.02,self.fields[k].value()) for k in ("sx","sy","sz")]
  numbers={"mass":max(.001,self.fields["mass"].value()),"gravity_scale":self.fields["gravity_scale"].value(),"friction":max(0.,self.fields["friction"].value()),"restitution":min(1.,max(0.,self.fields["restitution"].value())),"transparency":min(1.,max(0.,self.fields["transparency"].value()))}
  flags={k:self.fields[k].isChecked() for k in ("anchored","can_collide","enabled")}
  if (name==o.name and position==o.position and rotation==o.rotation and size==o.size and all(getattr(o,k)==v for k,v in numbers.items()) and all(getattr(o,k)==v for k,v in flags.items())):
   self.update_properties();return
  self.snapshot();o.name=name;o.position=position;o.rotation=rotation;o.size=size
  for k,v in numbers.items():setattr(o,k,v)
  for k,v in flags.items():setattr(o,k,v)
  self.refresh_all()
 def choose_color(self):
  o=self.scene.objects.get(self.selected)
  if o and o.kind in ("Part","Sphere","SpawnLocation") and not self.playing:
   c=QColorDialog.getColor(QColor.fromRgbF(*o.color),self)
   if c.isValid():self.snapshot();o.color=[c.redF(),c.greenF(),c.blueF()];self.refresh_all()
 def toggle_anchor(self):
  o=self.scene.objects.get(self.selected)
  if o and o.kind in ("Part","Sphere","SpawnLocation") and not self.playing:
   self.snapshot();o.anchored=not o.anchored;self.update_properties();self.refresh_view()
 def delete_selected(self):
  if self.selected and self.selected!=self.scene.root_id and not self.playing:self.snapshot();self.scene.remove(self.selected);self.selected=self.scene.root_id;self.refresh_all()
 def tree_menu(self,pos):
  item=self.tree.itemAt(pos)
  menu=QMenu(self)
  add_part=menu.addAction("Insert Part")
  add_sphere=menu.addAction("Insert Sphere")
  add_spawn=menu.addAction("Insert Spawn Location")
  add_script=menu.addAction("Insert Script")
  add_joint=menu.addAction("Insert Joint / Rope…")
  configure=menu.addAction("Configure Selected Constraint…")
  menu.addSeparator()
  duplicate=menu.addAction("Duplicate")
  delete=menu.addAction("Delete")
  chosen=menu.exec(self.tree.viewport().mapToGlobal(pos))
  if item:
   self.select(item.data(0,Qt.UserRole))
  if chosen==add_part:self.add_object("Part")
  elif chosen==add_sphere:self.add_object("Sphere")
  elif chosen==add_spawn:self.add_object("SpawnLocation")
  elif chosen==add_script:self.add_object("Script")
  elif chosen==add_joint:self.add_constraint_dialog()
  elif chosen==configure and self.selected:self.edit_constraint(self.selected)
  elif chosen==duplicate:self.duplicate_selected()
  elif chosen==delete:self.delete_selected()
 def load_script(self):
  self._script_edit_snapshot=False
  o=self.scene.objects.get(self.selected);self.script.blockSignals(True);self.script.setPlainText(o.script if o and o.kind=="Script" else "");self.script.setReadOnly(not(o and o.kind=="Script") or self.playing)
  self.trigger.setEnabled(bool(o and o.kind=="Script") and not self.playing)
  if o and o.kind=="Script":
   self.trigger.blockSignals(True);self.trigger.setCurrentText(o.run_on);self.trigger.blockSignals(False)
  self.script.blockSignals(False)
 def apply_script(self):
  o=self.scene.objects.get(self.selected)
  if o and o.kind=="Script" and not self.playing:
   source=self.script.toPlainText()
   if len(source)>2_000_000:
    self.script.blockSignals(True);self.script.setPlainText(o.script);self.script.blockSignals(False)
    self.write_log("Script rejected: maximum size is 2 MB.");return
   if not self._script_edit_snapshot:self.snapshot();self._script_edit_snapshot=True
   o.script=source
 def apply_trigger(self,value):
  o=self.scene.objects.get(self.selected)
  if o and o.kind=="Script" and not self.playing and o.run_on!=value:
   self.snapshot();o.run_on=value;self._script_edit_snapshot=False
 def run_selected_script(self):
  o=self.scene.objects.get(self.selected)
  if o and o.kind=="Script" and self.playing:
   if o.run_on=="Manual":self.runner.dispatch("Manual",o.parent_id,script_id=o.id)
   else:self.log.appendPlainText("Set this Script's trigger to Manual before running it directly.")
  elif o and o.kind=="Script":self.log.appendPlainText("Press Test first to run a Manual-trigger script.")
 def toggle_test(self):
  if self.playing:self.stop_test()
  else:self.start_test()
 def start_test(self):
  self.play_snapshot=copy.deepcopy(self.scene.to_dict())
  spawn=next((o for o in list(self.scene.objects.values()) if o.kind=="SpawnLocation" and o.enabled),None);base=spawn.position[:] if spawn else [0.,0.,0.]
  support_top=base[1]
  for surface in list(self.scene.objects.values()):
   if surface.kind not in ("Part","Sphere","SpawnLocation") or not surface.enabled or not surface.can_collide or not surface.anchored:continue
   if abs(surface.position[0]-base[0])<=(surface.size[0]+1.2)/2 and abs(surface.position[2]-base[2])<=(surface.size[2]+1.2)/2:
    support_top=max(support_top,surface.position[1]+surface.size[1]/2)
  self.floor=None
  if self.spawn_default_ground:
   self.floor=SceneObject(name="PlayFloor",kind="Part",position=[base[0],base[1]-.5,base[2]],size=[100,1,100],color=[.28,.31,.36],anchored=True)
   self.scene.add(self.floor)
  self.player=SceneObject(name="Player",kind="Part",position=[base[0],support_top+1.31,base[2]],size=[1.2,2.6,1.2],color=[.2,.8,.35],anchored=False,mass=70,friction=0.,transparency=1.)
  self.scene.add(self.player);self.player_id=self.player.id;self.spawn_position=self.player.position[:];self.character_parts=[]
  for name,kind,offset,size,color in [("Head","Sphere",[0,1.65,0],[.7,.7,.7],[.85,.68,.5]),("Torso","Part",[0,.35,0],[1.1,1.3,.55],[.2,.45,.9]),("LeftArm","Part",[-.8,.35,0],[.4,1.25,.45],[.85,.68,.5]),("RightArm","Part",[.8,.35,0],[.4,1.25,.45],[.85,.68,.5]),("LeftLeg","Part",[-.3,-1.05,0],[.48,1.1,.5],[.18,.22,.35]),("RightLeg","Part",[.3,-1.05,0],[.48,1.1,.5],[.18,.22,.35])]:
   part=SceneObject(name=name,kind=kind,position=[self.player.position[i]+offset[i] for i in range(3)],size=size,color=color,anchored=True,can_collide=False)
   self.scene.add(part,self.player_id);self.character_parts.append((part,offset))
  self.physics=PhysicsWorld(self.scene);self.runner.physics=self.physics;self.touching=set();self.touching_pairs=set();self.jump_buffer=0.;self.coyote_timer=0.;self.held_item_id=None;self.held_item_restore=None
  # Point the initial camera at nearby level geometry instead of always looking
  # down -Z, which can leave all placed parts behind the player.
  character_ids={part.id for part,_ in self.character_parts}|{self.player_id}
  candidates=[]
  for obj in list(self.scene.objects.values()):
   if obj.id in character_ids or obj.kind not in ("Part","Sphere","SpawnLocation") or not obj.enabled or obj.transparency>=1.0:continue
   dx=obj.position[0]-self.player.position[0];dy=obj.position[1]-(self.player.position[1]+1.15);dz=obj.position[2]-self.player.position[2]
   horizontal=(dx*dx+dz*dz)**.5
   if horizontal<1.0 and dy<0:continue
   distance=(dx*dx+dy*dy+dz*dz)**.5
   if distance>1e-6:candidates.append((distance,dx,dy,dz))
  if candidates:
   candidates.sort(key=lambda item:item[0])
   nearby=candidates[:min(5,len(candidates))]
   target=[sum(v[i+1] for v in nearby)/len(nearby) for i in range(3)]
   horizontal=(target[0]*target[0]+target[2]*target[2])**.5
   self.camera_yaw=math.degrees(math.atan2(target[0],-target[2]))%360.0 if horizontal>1e-4 else 0.0
   self.camera_pitch=max(-35.0,min(35.0,math.degrees(math.atan2(target[1],max(horizontal,1e-4)))))
  else:self.camera_yaw=0.;self.camera_pitch=-8.
  self.runner.scene=self.scene;self.runner.camera_yaw=self.camera_yaw;self.runner.camera_pitch=self.camera_pitch;self.playing=True;self.runner.run();self.keys=set();self.last_tick=time.monotonic();self.timer.start(16)
  self.test_action.setText("■ Stop Test");self.stop_action.setEnabled(True);self.graphics_action.setEnabled(True);self.menu_stop_action.setEnabled(True);self.timer.setInterval(max(1,round(1000/self.graphics_settings["fps"])));self.script.setReadOnly(True);self.viewport.enter_first_person([self.player_id]+[part.id for part,_ in self.character_parts]);self.viewport.set_first_person_camera([self.player.position[0],self.player.position[1]+1.15,self.player.position[2]],self.camera_yaw,self.camera_pitch);self.statusBar().showMessage("First-person Test — WASD move, mouse look, Space jump, Esc releases mouse; F1 opens graphics settings")
  self.refresh_all();self.viewport.setFocus()
 def stop_test(self):
  if not self.playing:return
  self.timer.stop();self.runner.stop();self.scene=Scene.from_dict(self.play_snapshot);self.runner.scene=self.scene;self.playing=False;self.keys=set();self.viewport.exit_first_person();self.script.setReadOnly(False)
  self.test_action.setText("▶ Test");self.stop_action.setEnabled(False);self.graphics_action.setEnabled(False);self.menu_stop_action.setEnabled(False);self.refresh_all();self.select(self.selected if self.selected in self.scene.objects else self.scene.root_id);self.statusBar().showMessage("Edit mode")
 def tick(self):
  try:self._tick_impl()
  except Exception:
   self.write_log(traceback.format_exc());self.stop_test()
 def _tick_impl(self):
  dt=min(.05,time.monotonic()-self.last_tick);self.last_tick=time.monotonic();p=self.scene.objects.get(self.player_id)
  if not p:return
  # Recover from an unbounded fall if a level has no reachable floor. This is
  # deliberately far below normal build space, so ordinary negative Y levels
  # remain usable. Rebase every Verlet cache to avoid a huge stale velocity.
  if any(not math.isfinite(v) for v in p.position) or p.position[1] < -500.0 or max(abs(v) for v in p.position)>1e6:
   p.position=self.spawn_position[:]
   self.physics.velocity[p.id]=[0.,0.,0.]
   self.physics._reported_velocity[p.id]=[0.,0.,0.]
   self.physics.previous_position[p.id]=p.position[:]
   self.physics.previous_dt[p.id]=max(dt,1e-6)
   self.physics.last_position[p.id]=p.position[:]
   self.physics.grounded.discard(p.id)
   self.jump_buffer=0.;self.coyote_timer=0.
   self.write_log("Player respawned: fell below the safety boundary.")
  self.camera_yaw=self.viewport.camera_yaw;self.camera_pitch=self.viewport.camera_pitch
  yaw=math.radians(self.camera_yaw);pitch=math.radians(self.camera_pitch)
  self.runner.game_state.CameraPosition=Vector3(p.position[0],p.position[1]+1.15,p.position[2])
  self.runner.game_state.CameraDirection=Vector3(math.sin(yaw)*math.cos(pitch),math.sin(pitch),-math.cos(yaw)*math.cos(pitch))
  vel=self.physics.velocity.setdefault(p.id,[0.,0.,0.]);speed=14. if "SHIFT" in self.keys else 8.
  move_x=("D" in self.keys)-("A" in self.keys);move_z=("S" in self.keys)-("W" in self.keys)
  length=(move_x*move_x+move_z*move_z)**.5
  if length>0:move_x/=length;move_z/=length
  right=camera_right(self.camera_yaw);forward=camera_forward(self.camera_yaw,0.0)
  vel[0]=(right[0]*move_x+forward[0]*(-move_z))*speed;vel[2]=(right[2]*move_x+forward[2]*(-move_z))*speed
  self.jump_buffer=max(0.,self.jump_buffer-dt)
  if p.id in self.physics.grounded:self.coyote_timer=.12
  else:self.coyote_timer=max(0.,self.coyote_timer-dt)
  if self.jump_buffer>0 and self.coyote_timer>0:
   vel[1]=10.;self.physics.grounded.discard(p.id);self.jump_buffer=0.;self.coyote_timer=0.
  self.physics.step(dt)
  # Resolve projectile/NPC contacts once, then remove spent projectiles.
  for pair in list(self.physics.contacts):
   ids=list(pair)
   if len(ids)!=2:continue
   first=self.scene.objects.get(ids[0]);second=self.scene.objects.get(ids[1])
   if first is None or second is None:continue
   projectile=first if first.is_projectile else second if second.is_projectile else None
   target=second if projectile is first else first if projectile is second else None
   if projectile is not None and target is not None and target.is_npc and target.enabled:
    ObjectProxy(target,self.scene_changed.emit,self.scene,self.physics,self.runner.dispatch).TakeDamage(projectile.damage,ObjectProxy(projectile,self.scene_changed.emit,self.scene,self.physics,self.runner.dispatch))
    self.scene.remove(projectile.id);self.scene_changed.emit()
  new_touching=set()
  current_contacts=set(self.physics.contacts)
  for pair in current_contacts-self.touching_pairs:
   ids=list(pair)
   if len(ids)==2:
    a=self.scene.objects.get(ids[0]);b=self.scene.objects.get(ids[1])
    if a is not None and b is not None:
     self.runner.dispatch("Touched",a.id,ObjectProxy(b,self.scene_changed.emit,self.scene,self.physics,self.runner.dispatch))
     self.runner.dispatch("Touched",b.id,ObjectProxy(a,self.scene_changed.emit,self.scene,self.physics,self.runner.dispatch))
  self.touching_pairs=current_contacts
  for oid,o in list(self.scene.objects.items()):
   if o.kind not in ("Part","Sphere","SpawnLocation"):continue
   if oid==p.id:continue
   if o and oid!=p.id and o.parent_id!=p.id and o.enabled and frozenset((p.id,oid)) not in current_contacts and abs(p.position[0]-o.position[0])<(p.size[0]+o.size[0])/2 and abs(p.position[2]-o.position[2])<(p.size[2]+o.size[2])/2 and abs(p.position[1]-o.position[1])<(p.size[1]+o.size[1])/2:
    new_touching.add(oid)
    if oid not in self.touching:self.runner.dispatch("Touched",oid)
  self.touching=new_touching
  for part,offset in self.character_parts:part.position=[p.position[i]+offset[i] for i in range(3)]
  if self.held_item_id is not None:
   held=self.scene.objects.get(self.held_item_id)
   if held is not None:
    forward=camera_forward(self.camera_yaw,self.camera_pitch)
    right=camera_right(self.camera_yaw)
    up=(right[1]*forward[2]-right[2]*forward[1],right[2]*forward[0]-right[0]*forward[2],right[0]*forward[1]-right[1]*forward[0])
    eye=(p.position[0],p.position[1]+1.15,p.position[2])
    # Keep the item at one camera-relative offset, derived from the exact same
    # basis as player movement and the rendered camera (not a second trig formula).
    held.position=[eye[i]+forward[i]*1.35+right[i]*.38-up[i]*.28 for i in range(3)]
    held.rotation=[self.camera_pitch,-self.camera_yaw,0.]
  self.viewport.set_first_person_camera([p.position[0],p.position[1]+1.15,p.position[2]],self.camera_yaw,self.camera_pitch);moving=self.moving_ids[:]
  if self.held_item_id is not None and self.held_item_id not in moving:moving.append(self.held_item_id)
  self.viewport.update_positions(self.scene,moving)
 def eventFilter(self,obj,event):
  # Menus and modal dialogs must receive their own keyboard input.
  if self.playing and (QApplication.activeModalWidget() is not None or QApplication.activePopupWidget() is not None):
   return super().eventFilter(obj,event)
  # Route viewport clicks explicitly through the gameplay handler before Qt
  # delivers them to the GL widget. Returning True prevents a duplicate click.
  if self.playing and obj is self.viewport and event.type()==QEvent.MouseButtonPress and event.button()==Qt.LeftButton:
   self.viewport.handle_game_click()
   event.accept()
   return True
  if self.playing and event.type()==QEvent.KeyPress and event.key()==Qt.Key_Escape:
   self.viewport.release_mouse_capture();self.statusBar().showMessage("Mouse released — click the viewport to recapture; WASD still moves")
   return True
  # First-person viewport clicks are dispatched directly by SceneViewport.
  if self.playing and event.type() in (QEvent.KeyPress,QEvent.KeyRelease):
   mapping={Qt.Key_W:"W",Qt.Key_A:"A",Qt.Key_S:"S",Qt.Key_D:"D",Qt.Key_Space:"SPACE",Qt.Key_Shift:"SHIFT",Qt.Key_Q:"Q"};key=mapping.get(event.key())
   if key:
    if event.type()==QEvent.KeyPress:
     if key not in self.keys:
      if key=="SPACE":self.jump_buffer=.12
      if key=="Q":self.drop_held_item()
      self.runner.dispatch("KeyPressed",None,key)
     self.keys.add(key)
    else:self.keys.discard(key)
    return True
  return super().eventFilter(obj,event)
 def keyPressEvent(self,e):
  if self.playing:
   k=e.key();mapping={Qt.Key_W:"W",Qt.Key_A:"A",Qt.Key_S:"S",Qt.Key_D:"D",Qt.Key_Space:"SPACE",Qt.Key_Shift:"SHIFT",Qt.Key_Q:"Q"}
   if k in mapping:
    key=mapping[k];self.keys.add(key)
    if key=="SPACE":self.jump_buffer=.12
    if key=="Q":self.drop_held_item()
    self.runner.dispatch("KeyPressed",None,key)
    e.accept();return
  super().keyPressEvent(e)
 def keyReleaseEvent(self,e):
  mapping={Qt.Key_W:"W",Qt.Key_A:"A",Qt.Key_S:"S",Qt.Key_D:"D",Qt.Key_Space:"SPACE",Qt.Key_Shift:"SHIFT",Qt.Key_Q:"Q"}
  if e.key() in mapping:self.keys.discard(mapping[e.key()]);e.accept();return
  super().keyReleaseEvent(e)
 def save_project(self):
  if self.playing:
   self.statusBar().showMessage("Stop Test before saving the edit project.");return
  if not self.path:self.path=QFileDialog.getSaveFileName(self,"Save project","","PyStudio Project (*.rbxpy)")[0]
  if self.path:
   try:save_project(self.path,self.scene);self.statusBar().showMessage("Saved "+self.path)
   except Exception as e:QMessageBox.critical(self,"Save failed",str(e))
 def open_project(self):
  path=QFileDialog.getOpenFileName(self,"Open project","","PyStudio Project (*.rbxpy)")[0]
  if path:
   try:self.stop_test();self.scene=load_project(path);self.path=path;self.undo_stack.clear();self.redo_stack.clear();self.selected=self.scene.root_id;self.refresh_all()
   except Exception as e:QMessageBox.critical(self,"Open failed",str(e))
 def new_project(self):
  self.stop_test();self.scene=Scene();self.path=None;self.undo_stack.clear();self.redo_stack.clear();self.selected=self.scene.root_id;self.refresh_all()
 def undo(self):
  if not self.undo_stack or self.playing:return
  self.redo_stack.append(copy.deepcopy(self.scene.to_dict()));self.scene=Scene.from_dict(self.undo_stack.pop());self.refresh_all()
 def redo(self):
  if not self.redo_stack or self.playing:return
  self.undo_stack.append(copy.deepcopy(self.scene.to_dict()));self.scene=Scene.from_dict(self.redo_stack.pop());self.refresh_all()
 def closeEvent(self,event):
  self.stop_test();event.accept()
if __name__=="__main__":
 app=QApplication(sys.argv);app.setStyle("Fusion");w=Editor();w.show();sys.exit(app.exec())
