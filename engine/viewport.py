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
        self.meshes={}; self.selected=None; self._scene=None
        axis=gl.GLAxisItem(); axis.setSize(3,3,3); self.addItem(axis)
    def _cube(self, size):
        x,y,z=[max(.02,float(v))/2 for v in size]
        verts=np.array([[-x,-y,-z],[x,-y,-z],[x,y,-z],[-x,y,-z],[-x,-y,z],[x,-y,z],[x,y,z],[-x,y,z]],dtype=float)
        faces=np.array([[0,1,2],[0,2,3],[4,6,5],[4,7,6],[0,4,5],[0,5,1],[1,5,6],[1,6,2],[2,6,7],[2,7,3],[3,7,4],[3,4,0]])
        return gl.MeshData(vertexes=verts,faces=faces)
    def rebuild(self,scene):
        self._scene=scene
        for item in self.meshes.values(): self.removeItem(item)
        self.meshes={}
        for obj in scene.objects.values():
            if obj.kind not in ("Part","Sphere","SpawnLocation"): continue
            mesh=gl.MeshData.sphere(rows=16,cols=24) if obj.kind=="Sphere" else self._cube(obj.size)
            color=list(obj.color)+[1.0-obj.transparency]
            item=gl.GLMeshItem(meshdata=mesh,smooth=obj.kind=="Sphere",shader="shaded",drawEdges=obj.transparency<.999,edgeColor=(.12,.14,.18,1),color=color)
            if obj.kind == "Sphere": item.scale(max(.02,obj.size[0])/2,max(.02,obj.size[1])/2,max(.02,obj.size[2])/2)
            item.translate(*obj.position)
            if any(obj.rotation): item.rotate(obj.rotation[0],1,0,0); item.rotate(obj.rotation[1],0,1,0); item.rotate(obj.rotation[2],0,0,1)
            self.addItem(item); self.meshes[obj.id]=item
            if obj.id==self.selected: item.setColor((1.0,.72,.18,1))
    def follow(self,position):
        self.opts["center"]=QVector3D(float(position[0]),float(position[1]),float(position[2]))
        self.update()
    def select(self,object_id):
        self.selected=object_id
        if self._scene is not None: self.rebuild(self._scene)
