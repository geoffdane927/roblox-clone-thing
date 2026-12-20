"""3D viewport widgets."""
import math
import numpy as np
import pyqtgraph.opengl as gl
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QVector3D, QCursor, QSurfaceFormat, QMatrix4x4
from OpenGL import GL
from .camera import camera_forward,camera_right,camera_up
from PySide6.QtWidgets import QLabel

class SceneViewport(gl.GLViewWidget):
    object_clicked=Signal(str)
    global_clicked=Signal()

    def __init__(self,parent=None):
        super().__init__(parent)
        # Request a multisampled framebuffer before Qt creates the GL context.
        surface_format=QSurfaceFormat()
        surface_format.setRenderableType(QSurfaceFormat.OpenGL)
        surface_format.setVersion(2,1)
        surface_format.setSamples(4)
        surface_format.setDepthBufferSize(24)
        surface_format.setStencilBufferSize(8)
        surface_format.setSwapInterval(1)
        self.setFormat(surface_format)
        self.setFocusPolicy(Qt.StrongFocus)
        # Qt otherwise emits mouseMoveEvent only while a button is held.
        self.setMouseTracking(True)
        self.setBackgroundColor((30,34,43))
        self.setCameraPosition(distance=22,elevation=22,azimuth=45)
        self.first_person=False; self.camera_yaw=0.0; self.camera_pitch=0.0; self._ignore_mouse_warp=False; self._mouse_look_active=False; self._fp_position=(0.0,0.0,0.0)
        self.crosshair=QLabel("+",self); self.crosshair.setAlignment(Qt.AlignCenter)
        self.crosshair.setStyleSheet("QLabel { color: white; font-size: 24px; font-weight: bold; background: transparent; }")
        self.crosshair.setAttribute(Qt.WA_TransparentForMouseEvents,True); self.crosshair.hide()
        self.meshes={}; self._mesh_state={}; self.selected=None; self._scene=None; self.first_person_hidden_ids=set()
        self.graphics_settings={"render_distance":250,"lighting":True,"anti_aliasing":True,"quality":"High"}
        self.constraint_items={}
        axis=gl.GLAxisItem(); axis.setSize(3,3,3); self.addItem(axis)

    def initializeGL(self):
        super().initializeGL()
        GL.glEnable(GL.GL_DEPTH_TEST)
        GL.glDepthFunc(GL.GL_LEQUAL)
        if self.graphics_settings.get('anti_aliasing',True):
            GL.glEnable(GL.GL_MULTISAMPLE)
            GL.glEnable(GL.GL_LINE_SMOOTH)
            GL.glHint(GL.GL_LINE_SMOOTH_HINT,GL.GL_NICEST)
        GL.glClearDepth(1.0)

    def _cube(self, size):
        x,y,z=[max(.02,float(v))/2 for v in size]
        verts=np.array([[-x,-y,-z],[x,-y,-z],[x,y,-z],[-x,y,-z],[-x,-y,z],[x,-y,z],[x,y,z],[-x,y,z]],dtype=float)
        faces=np.array([[0,1,2],[0,2,3],[4,6,5],[4,7,6],[0,4,5],[0,5,1],[1,5,6],[1,6,2],[2,6,7],[2,7,3],[3,7,4],[3,4,0]])
        return gl.MeshData(vertexes=verts,faces=faces)
    def set_graphics_settings(self, settings):
        """Apply Play-mode quality options and refresh visibility/shaders."""
        merged=dict(self.graphics_settings)
        if isinstance(settings,dict):
            distance=settings.get("render_distance",merged["render_distance"])
            try: distance=int(distance)
            except (TypeError,ValueError,OverflowError): distance=merged["render_distance"]
            merged["render_distance"]=max(25,min(2000,distance))
            merged["lighting"]=bool(settings.get("lighting",merged["lighting"]))
            merged["anti_aliasing"]=bool(settings.get("anti_aliasing",merged.get("anti_aliasing",True)))
            quality=str(settings.get("quality",merged.get("quality","High"))).title()
            merged["quality"]=quality if quality in ("Low","Medium","High","Ultra") else "High"
        self.graphics_settings=merged
        if self.context() is not None and self.context().isValid():
            self.makeCurrent()
            try:
                if merged["anti_aliasing"]:
                    GL.glEnable(GL.GL_MULTISAMPLE); GL.glEnable(GL.GL_LINE_SMOOTH)
                else:
                    GL.glDisable(GL.GL_MULTISAMPLE); GL.glDisable(GL.GL_LINE_SMOOTH)
            finally:
                self.doneCurrent()
        if self._scene is not None:
            self.rebuild(self._scene)

    def enter_first_person(self,hidden_object_ids=()):
        """Enter Play view and hide the local avatar meshes from its own camera."""
        self.first_person_hidden_ids=set(hidden_object_ids)
        self.first_person=True
        if self._scene is not None:
            for oid,obj in list(self._scene.objects.items()):
                item=self.meshes.get(oid)
                if item is not None:item.setVisible(self._object_visible(obj))
        self._last_mouse_pos=None
        self.crosshair.show()
        self._position_crosshair()
        # Start mouse look immediately; no mouse button is required.
        self._mouse_look_active=True
        self.setCursor(Qt.BlankCursor)
        QCursor.setPos(self.mapToGlobal(self.rect().center()))
        self._ignore_mouse_warp=True

    def release_mouse_capture(self):
        self._mouse_look_active=False
        self._ignore_mouse_warp=False
        self.unsetCursor()
        self._last_mouse_pos=None

    def exit_first_person(self):
        self.release_mouse_capture()
        self.first_person=False
        self.first_person_hidden_ids.clear()
        if self._scene is not None:
            for oid,obj in list(self._scene.objects.items()):
                item=self.meshes.get(oid)
                if item is not None:item.setVisible(self._object_visible(obj))
        self.crosshair.hide()
        self.setCameraPosition(distance=22,elevation=22,azimuth=45)

    def set_first_person_camera(self,position,yaw,pitch):
        if not self.first_person:
            return
        self.camera_yaw=float(yaw)
        self.camera_pitch=max(-85.0,min(85.0,float(pitch)))
        self._fp_position=tuple(float(v) for v in position)
        # Render-distance culling uses opts['center']; keep it synchronized with
        # the actual first-person eye or distant world geometry disappears while
        # the camera itself continues moving.
        self.opts["center"]=QVector3D(*self._fp_position)
        self.update()

    def viewMatrix(self):
        """Build both editor and Play cameras in the engine's Y-up coordinate system.

        pyqtgraph's default GLViewWidget camera is Z-up. Using its default
        matrix in Edit mode made world Y appear sideways relative to physics,
        whose gravity and movement axes are Y-up. Keep the normal orbit controls
        (center, distance, azimuth and elevation), but construct their view
        matrix with an explicit Y-up basis.
        """
        matrix=QMatrix4x4()
        if self.first_person:
            forward=QVector3D(*camera_forward(self.camera_yaw,self.camera_pitch))
            eye=QVector3D(*self._fp_position)
            matrix.lookAt(eye,eye+forward,QVector3D(0,1,0))
            return matrix

        center=self._camera_center()
        distance=max(0.01,float(self.opts.get("distance",22.0)))
        elevation=max(-89.0,min(89.0,float(self.opts.get("elevation",22.0))))
        azimuth=float(self.opts.get("azimuth",45.0))
        elev=math.radians(elevation);azim=math.radians(azimuth)
        horizontal=distance*math.cos(elev)
        eye=QVector3D(
            center[0]+horizontal*math.sin(azim),
            center[1]+distance*math.sin(elev),
            center[2]+horizontal*math.cos(azim),
        )
        target=QVector3D(*center)
        matrix.lookAt(eye,target,QVector3D(0,1,0))
        return matrix

    @staticmethod
    def _inverse_rotate(rotation,vector):
        x,y,z=np.radians(rotation)
        cx,sx=np.cos(x),np.sin(x);cy,sy=np.cos(y),np.sin(y);cz,sz=np.cos(z),np.sin(z)
        vx,vy,vz=[float(v) for v in vector]
        vx,vy=cz*vx+sz*vy,-sz*vx+cz*vy
        vx,vz=cy*vx-sy*vz,sy*vx+cy*vz
        vy,vz=cx*vy+sx*vz,-sx*vy+cx*vz
        return np.array([vx,vy,vz],dtype=float)

    def raycast(self,screen_x,screen_y):
        """Pick the nearest physical object along the first-person view ray."""
        if not self.first_person or self.width()<=0 or self.height()<=0 or self._scene is None:
            return None
        nx=2.0*float(screen_x)/self.width()-1.0
        ny=1.0-2.0*float(screen_y)/self.height()
        forward=np.asarray(camera_forward(self.camera_yaw,self.camera_pitch),dtype=float)
        right=np.asarray(camera_right(self.camera_yaw),dtype=float)
        up=np.asarray(camera_up(self.camera_yaw,self.camera_pitch),dtype=float)
        tangent=math.tan(math.radians(30.0))
        direction=forward+right*(nx*self.width()/self.height()*tangent)+up*(ny*tangent)
        direction/=max(1e-12,np.linalg.norm(direction))
        origin=np.asarray(self._fp_position,dtype=float)
        nearest=None;nearest_t=float("inf")
        for obj in list(self._scene.objects.values()):
            if (obj.kind not in ("Part","Sphere","SpawnLocation") or not obj.enabled
                    or obj.transparency>=1.0 or obj.id in self.first_person_hidden_ids):
                continue
            local_origin=self._inverse_rotate(obj.rotation,origin-np.asarray(obj.position,dtype=float))
            local_direction=self._inverse_rotate(obj.rotation,direction)
            half=np.maximum(np.asarray(obj.size,dtype=float)*.5,.01)
            if obj.kind=="Sphere":
                a=float(np.sum((local_direction/half)**2))
                b=2.0*float(np.sum(local_origin*local_direction/(half*half)))
                c=float(np.sum((local_origin/half)**2)-1.0)
                disc=b*b-4*a*c
                if disc<0 or a<1e-12:continue
                roots=((-b-math.sqrt(disc))/(2*a),(-b+math.sqrt(disc))/(2*a))
                hit=next((t for t in roots if t>=0),None)
            else:
                t_min=0.0;t_max=float("inf");valid=True
                for axis in range(3):
                    if abs(local_direction[axis])<1e-10:
                        if abs(local_origin[axis])>half[axis]:valid=False;break
                    else:
                        t1=(-half[axis]-local_origin[axis])/local_direction[axis]
                        t2=(half[axis]-local_origin[axis])/local_direction[axis]
                        t_min=max(t_min,min(t1,t2));t_max=min(t_max,max(t1,t2))
                        if t_min>t_max:valid=False;break
                hit=t_min if valid and t_max>=0 else None
            if hit is not None and hit<nearest_t:
                nearest_t=hit;nearest=obj.id
        return nearest

    def _position_crosshair(self):
        self.crosshair.setGeometry((self.width()-32)//2,(self.height()-32)//2,32,32)

    def resizeEvent(self,event):
        super().resizeEvent(event)
        self._position_crosshair()

    def handle_game_click(self):
        """Dispatch one first-person click through the crosshair ray and global input."""
        if not self.first_person:
            return None
        target=self.raycast(self.width()*.5,self.height()*.5)
        if target is not None:
            self.object_clicked.emit(target)
        # Global input is unconditional: clicking empty sky is still a click.
        self.global_clicked.emit()
        self._mouse_look_active=True
        self.setFocus(Qt.MouseFocusReason)
        self.setCursor(Qt.BlankCursor)
        QCursor.setPos(self.mapToGlobal(self.rect().center()))
        self._ignore_mouse_warp=True
        return target

    def mousePressEvent(self,event):
        if self.first_person:
            if event.button()==Qt.LeftButton:
                self.handle_game_click()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self,event):
        if self.first_person and self._mouse_look_active:
            pos=event.position().toPoint();center=self.rect().center()
            if self._ignore_mouse_warp and (pos-center).manhattanLength()<=1:
                self._ignore_mouse_warp=False;event.accept();return
            self._ignore_mouse_warp=False
            delta=pos-center
            self.camera_yaw=(self.camera_yaw+delta.x()*0.18)%360.0
            self.camera_pitch=max(-85.0,min(85.0,self.camera_pitch-delta.y()*0.18))
            QCursor.setPos(self.mapToGlobal(center));self._ignore_mouse_warp=True
            event.accept()
            return
        super().mouseMoveEvent(event)

    def leaveEvent(self,event):
        # Cursor recentering can generate a synthetic Leave event.
        # Keep first-person look active until Esc or an explicit UI action.
        if not self._mouse_look_active:
            super().leaveEvent(event)

    def _camera_center(self):
        center=self.opts.get("center")
        if center is None:return (0.0,0.0,0.0)
        try:return (float(center.x()),float(center.y()),float(center.z()))
        except (AttributeError,TypeError,ValueError):return (0.0,0.0,0.0)

    def _within_render_distance(self,obj):
        center=self._camera_center()
        distance=self.graphics_settings["render_distance"]
        return sum((float(obj.position[i])-center[i])**2 for i in range(3)) <= distance*distance

    def _object_visible(self,obj):
        """Apply distance culling and hide the local avatar in first-person mode."""
        return (obj.enabled and obj.transparency < 1.0
                and obj.id not in self.first_person_hidden_ids
                and self._within_render_distance(obj))

    def rebuild(self,scene):
        """Synchronize visible meshes without recreating unchanged geometry."""
        self._scene=scene
        # Fully transparent colliders (notably the invisible Play-mode player
        # body) must never enter the render list. Drawing an alpha-zero mesh can
        # still write to the depth buffer, occluding the world from a camera
        # positioned inside that collider.
        desired={o.id:o for o in list(scene.objects.values())
                 if o.kind in ("Part","Sphere","SpawnLocation") and o.enabled
                 and o.transparency < 1.0}
        for object_id in list(self.meshes):
            if object_id not in desired:
                self.removeItem(self.meshes.pop(object_id))
                self._mesh_state.pop(object_id,None)
        for obj in desired.values():
            signature=(obj.kind,tuple(obj.size),obj.transparency,self.graphics_settings["lighting"],self.graphics_settings["quality"])
            if obj.id not in self.meshes or self._mesh_state.get(obj.id)!=signature:
                old=self.meshes.pop(obj.id,None)
                if old is not None:self.removeItem(old)
                detail={"Low":(12,18),"Medium":(20,30),"High":(32,48),"Ultra":(48,72)}[self.graphics_settings["quality"]]
                mesh=gl.MeshData.sphere(rows=detail[0],cols=detail[1]) if obj.kind=="Sphere" else self._cube(obj.size)
                shader="shaded" if self.graphics_settings["lighting"] else "balloon"
                item=gl.GLMeshItem(meshdata=mesh,smooth=True,shader=shader,
                                   drawEdges=obj.transparency<.999,edgeColor=(.08,.09,.12,.9),
                                   color=tuple(obj.color)+(1.0-obj.transparency,))
                self.addItem(item);self.meshes[obj.id]=item;self._mesh_state[obj.id]=signature
            item=self.meshes[obj.id]
            self._apply_transform(item,obj)
            item.setVisible(self._object_visible(obj))
            self._set_item_color(obj.id,obj)
        self._sync_constraints(scene)

    @staticmethod
    def _rotate_vector(rotation,vector):
        x,y,z=np.radians(rotation);cx,sx=np.cos(x),np.sin(x);cy,sy=np.cos(y),np.sin(y);cz,sz=np.cos(z),np.sin(z)
        vx,vy,vz=[float(n) for n in vector]
        vy,vz=cx*vy-sx*vz,sx*vy+cx*vz
        vx,vz=cy*vx+sy*vz,-sy*vx+cy*vz
        return np.array([cz*vx-sz*vy,sz*vx+cz*vy,vz],dtype=float)

    def _sync_constraints(self,scene):
        kinds=("Hinge","Motor","BallSocket","Weld","Rope","Spring")
        desired={o.id:o for o in list(scene.objects.values()) if o.kind in kinds and o.enabled}
        for oid in list(self.constraint_items):
            if oid not in desired:
                self.removeItem(self.constraint_items.pop(oid))
        colors={"Hinge":(0.25,.8,1.,1.),"Motor":(1.,.35,.8,1.),"BallSocket":(.4,1.,.7,1.),"Weld":(.8,.8,.85,1.),"Rope":(1.,.8,.25,1.),"Spring":(1.,.45,.15,1.)}
        for oid,joint in desired.items():
            a=scene.objects.get(joint.parent_id);b=scene.objects.get(joint.connected_to)
            if a is None or b is None or not a.enabled or not b.enabled:
                if oid in self.constraint_items:self.constraint_items[oid].setVisible(False)
                continue
            pa=np.array(a.position,dtype=float)+self._rotate_vector(a.rotation,joint.attachment_a)
            pb=np.array(b.position,dtype=float)+self._rotate_vector(b.rotation,joint.attachment_b)
            if joint.kind in ("Hinge","Motor"):
                axis=self._rotate_vector(a.rotation,joint.axis);norm=np.linalg.norm(axis)
                axis=axis/norm if norm>1e-9 else np.array([0.,1.,0.])
                center=(pa+pb)*.5
                points=np.array([center-axis*.65,center+axis*.65])
            elif joint.kind=="Spring":
                delta=pb-pa;norm=np.linalg.norm(delta)
                if norm<1e-8:direction=np.array([1.,0.,0.]);norm=1.
                else:direction=delta/norm
                reference=np.array([0.,1.,0.]) if abs(direction[1])<.9 else np.array([1.,0.,0.])
                side=np.cross(direction,reference);side/=max(1e-9,np.linalg.norm(side))
                points=[]
                for i in range(25):
                    t=i/24.;wave=np.sin(t*math.pi*12.)*.18 if 0<i<24 else 0.
                    points.append(pa+delta*t+side*wave)
                points=np.array(points)
            else:points=np.array([pa,pb])
            visible=self._within_render_distance(a) and self._within_render_distance(b)
            item=self.constraint_items.get(oid)
            if item is None:
                item=gl.GLLinePlotItem(pos=points,color=colors[joint.kind],width=2,antialias=True,mode="line_strip")
                self.addItem(item);self.constraint_items[oid]=item
            else:item.setData(pos=points,color=colors[joint.kind],width=2,antialias=True,mode="line_strip")
            item.setVisible(visible)

    def _apply_transform(self,item,obj):
        item.resetTransform()
        if obj.kind=="Sphere":item.scale(max(.02,obj.size[0])/2,max(.02,obj.size[1])/2,max(.02,obj.size[2])/2)
        item.translate(*obj.position)
        if any(obj.rotation):
            item.rotate(obj.rotation[0],1,0,0);item.rotate(obj.rotation[1],0,1,0);item.rotate(obj.rotation[2],0,0,1)
    def update_positions(self,scene,object_ids):
        """Update only moving objects during Play; full sync handles edits."""
        self._scene=scene
        for object_id in object_ids:
            obj=scene.objects.get(object_id);item=self.meshes.get(object_id)
            if obj is not None and item is not None and obj.enabled:
                self._apply_transform(item,obj)
                item.setVisible(self._object_visible(obj))
        self._sync_constraints(scene)
    def _set_item_color(self,object_id,obj):
        item=self.meshes.get(object_id)
        if item is None:return
        if object_id==self.selected:
            item.setColor((1.0,.72,.18,1.0-obj.transparency))
        else:
            item.setColor(tuple(obj.color)+(1.0-obj.transparency,))
    def follow(self,position):
        self.opts["center"]=QVector3D(float(position[0]),float(position[1]),float(position[2]))
        if self._scene is not None:
            for oid,obj in list(self._scene.objects.items()):
                item=self.meshes.get(oid)
                if item is not None:item.setVisible(self._object_visible(obj))
            self._sync_constraints(self._scene)
        self.update()
    def select(self,object_id):
        previous=self.selected
        self.selected=object_id
        if self._scene is not None:
            for oid in {previous,object_id}:
                obj=self._scene.objects.get(oid)
                if obj is not None:self._set_item_color(oid,obj)
