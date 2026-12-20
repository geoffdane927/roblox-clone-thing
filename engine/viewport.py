"""3D viewport widgets."""
import numpy as np
import pyqtgraph.opengl as gl
from PySide6.QtCore import Qt
from PySide6.QtGui import QVector3D

class SceneViewport(gl.GLViewWidget):
    def __init__(self,parent=None):
        super().__init__(parent)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setBackgroundColor((30,34,43))
        self.setCameraPosition(distance=22,elevation=22,azimuth=45)
        self.grid=gl.GLGridItem(); self.grid.setSize(40,40); self.grid.setSpacing(1,1); self.addItem(self.grid)
        self.meshes={}; self._mesh_state={}; self.selected=None; self._scene=None
        self.graphics_settings={"render_distance":250,"lighting":True,"grid":True}
        axis=gl.GLAxisItem(); axis.setSize(3,3,3); self.addItem(axis)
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
            merged["grid"]=bool(settings.get("grid",merged["grid"]))
        self.graphics_settings=merged
        self.grid.setVisible(merged["grid"])
        if self._scene is not None:
            self.rebuild(self._scene)

    def _camera_center(self):
        center=self.opts.get("center")
        if center is None:return (0.0,0.0,0.0)
        try:return (float(center.x()),float(center.y()),float(center.z()))
        except (AttributeError,TypeError,ValueError):return (0.0,0.0,0.0)

    def _within_render_distance(self,obj):
        center=self._camera_center()
        distance=self.graphics_settings["render_distance"]
        return sum((float(obj.position[i])-center[i])**2 for i in range(3)) <= distance*distance

    def rebuild(self,scene):
        """Synchronize visible meshes without recreating unchanged geometry."""
        self._scene=scene
        desired={o.id:o for o in scene.objects.values()
                 if o.kind in ("Part","Sphere","SpawnLocation") and o.enabled}
        for object_id in list(self.meshes):
            if object_id not in desired:
                self.removeItem(self.meshes.pop(object_id))
                self._mesh_state.pop(object_id,None)
        for obj in desired.values():
            signature=(obj.kind,tuple(obj.size),obj.transparency,self.graphics_settings["lighting"])
            if obj.id not in self.meshes or self._mesh_state.get(obj.id)!=signature:
                old=self.meshes.pop(obj.id,None)
                if old is not None:self.removeItem(old)
                mesh=gl.MeshData.sphere(rows=16,cols=24) if obj.kind=="Sphere" else self._cube(obj.size)
                shader="shaded" if self.graphics_settings["lighting"] else "balloon"
                item=gl.GLMeshItem(meshdata=mesh,smooth=obj.kind=="Sphere",shader=shader,
                                   drawEdges=obj.transparency<.999,edgeColor=(.12,.14,.18,1),
                                   color=tuple(obj.color)+(1.0-obj.transparency,))
                self.addItem(item);self.meshes[obj.id]=item;self._mesh_state[obj.id]=signature
            item=self.meshes[obj.id]
            self._apply_transform(item,obj)
            item.setVisible(self._within_render_distance(obj))
            self._set_item_color(obj.id,obj)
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
                item.setVisible(self._within_render_distance(obj))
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
            for oid,obj in self._scene.objects.items():
                item=self.meshes.get(oid)
                if item is not None:item.setVisible(obj.enabled and self._within_render_distance(obj))
        self.update()
    def select(self,object_id):
        previous=self.selected
        self.selected=object_id
        if self._scene is not None:
            for oid in {previous,object_id}:
                obj=self._scene.objects.get(oid)
                if obj is not None:self._set_item_color(oid,obj)
