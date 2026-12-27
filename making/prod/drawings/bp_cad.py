"""Geometry side of the blueprint tool: loads the STEP, moves the joints, picks and measures faces/edges,
makes hidden-line views and sections (OpenCascade), finds holes, compares the STL print files with the model.
All lengths are millimetres in the frame of the STEP (z up, front of the robot looks to -y)."""
import os, io, json, math, hashlib, pickle, fnmatch, time
import numpy as np
from OCP.STEPCAFControl import STEPCAFControl_Reader
from OCP.TDocStd import TDocStd_Document
from OCP.TCollection import TCollection_ExtendedString
from OCP.XCAFDoc import XCAFDoc_DocumentTool, XCAFDoc_ShapeTool as ST
from OCP.TDataStd import TDataStd_Name
from OCP.TDF import TDF_Label
from OCP.TopLoc import TopLoc_Location
from OCP.collections import Sequence_TDF_Label
from OCP.TopoDS import TopoDS, TopoDS_Shape, TopoDS_Compound
from OCP.TopExp import TopExp_Explorer
from OCP.TopAbs import TopAbs_ShapeEnum as SE, TopAbs_Orientation as TO, TopAbs_State as TS
from OCP.BRep import BRep_Tool, BRep_Builder
from OCP.BRepLib import BRepLib
from OCP.BRepTools import BRepTools, BRepTools_WireExplorer
from OCP.BinTools import BinTools
from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
from OCP.GeomAbs import GeomAbs_CurveType as CT, GeomAbs_SurfaceType as SF
from OCP.GCPnts import GCPnts_TangentialDeflection
from OCP.GProp import GProp_GProps
from OCP.BRepGProp import BRepGProp
from OCP.BRepBndLib import BRepBndLib
from OCP.Bnd import Bnd_Box
from OCP.BRepMesh import BRepMesh_IncrementalMesh
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
from OCP.HLRBRep import HLRBRep_Algo, HLRBRep_HLRToShape
from OCP.HLRAlgo import HLRAlgo_Projector
from OCP.BRepClass3d import BRepClass3d_SolidClassifier
from OCP.IntCurvesFace import IntCurvesFace_ShapeIntersector
from OCP.gp import gp_Ax1, gp_Ax2, gp_Ax3, gp_Pnt, gp_Dir, gp_Trsf, gp_Lin, gp_Vec

VER = 12                                             # raise when the way geometry is computed changes (old cache is then ignored)
V = lambda *a: np.array(a, float)
DIRS = {'+x': V(1,0,0), '-x': V(-1,0,0), '+y': V(0,1,0), '-y': V(0,-1,0), '+z': V(0,0,1), '-z': V(0,0,-1)}
def unit(v): v = np.asarray(v, float); return v / np.linalg.norm(v)
def vec(d): return DIRS[d] if isinstance(d, str) else unit(d)
def xyz(p): return np.array([p.X(), p.Y(), p.Z()])
def explore(sh, what):
    e = TopExp_Explorer(sh, what)
    while e.More():
        yield e.Current(); e.Next()

class OutOfTime(Exception): pass

# ------------------------------------------------------------------ parts
class Inst:
    """One placed piece of the assembly. `id` is unique ('Servo#2'), `name` is the product name ('Servo')."""
    def __init__(s, id, name, shape, M=None): s.id, s.name, s.shape, s.M = id, name, shape, np.eye(4) if M is None else M; s._c = {}
    def moved(s, M):
        if np.allclose(M, np.eye(4)): return s
        t = gp_Trsf(); t.SetValues(*[float(v) for v in np.asarray(M)[:3].ravel()])
        return Inst(s.id, s.name, s.shape.Moved(TopLoc_Location(t)), M @ s.M)
    def memo(s, k, f):
        if k not in s._c: s._c[k] = f()
        return s._c[k]
    @property
    def bbox(s):
        def f():
            b = Bnd_Box(); b.SetGap(0.); BRepBndLib.AddOptimal_s(s.shape, b, False, False); return np.array([xyz(b.CornerMin()), xyz(b.CornerMax())])
        return s.memo('bb', f)
    @property
    def rough(s):
        def f():
            b = Bnd_Box(); BRepBndLib.Add_s(s.shape, b, False); return np.array([xyz(b.CornerMin()), xyz(b.CornerMax())])
        return s.memo('rb', f)
    @property
    def volume(s):
        def f():                                                    # from the fine mesh when the two differ: the exact way fails on some free-form faces
            g = GProp_GProps(); BRepGProp.VolumeProperties_s(s.shape, g); v = g.Mass(); P, T = s.mesh; w = float(np.einsum('ij,ij->i', P[T[:, 0]], np.cross(P[T[:, 1]], P[T[:, 2]])).sum() / 6); return w if abs(w / v - 1) > .01 else v
        return s.memo('vol', f)
    @property
    def mesh(s): return s.memo('mesh', lambda: mesh_of(s.shape))
    @property
    def curves(s): return s.memo('cur', lambda: list_curves(s.shape))
    @property
    def faces(s): return s.memo('fac', lambda: list_faces(s.shape))

def mesh_of(shape, lin=.05, ang=.25):
    BRepMesh_IncrementalMesh(shape, lin, False, ang, False); P = []; T = []; n = 0
    for f in explore(shape, SE.TopAbs_FACE):
        f = TopoDS.Face(f); loc = TopLoc_Location(); t = BRep_Tool.Triangulation_s(f, loc)
        if t is None: continue
        tr = loc.Transformation(); rev = f.Orientation() == TO.TopAbs_REVERSED
        p = np.array([xyz(t.Node(i).Transformed(tr)) for i in range(1, t.NbNodes() + 1)])
        q = np.array([t.Triangle(i).Get() for i in range(1, t.NbTriangles() + 1)]) - 1
        P.append(p); T.append((q[:, ::-1] if rev else q) + n); n += len(p)
    return (np.concatenate(P), np.concatenate(T)) if P else (np.zeros((0, 3)), np.zeros((0, 3), int))

def pts_of_curve(c, dev=.01, ang=.12):
    if c.GetType() == CT.GeomAbs_Line: return np.array([xyz(c.Value(c.FirstParameter())), xyz(c.Value(c.LastParameter()))])
    g = GCPnts_TangentialDeflection(c, ang, dev, 3); return np.array([xyz(g.Value(i)) for i in range(1, g.NbPoints() + 1)])

def list_curves(shape):
    out = []; seen = set()
    for e in explore(shape, SE.TopAbs_EDGE):
        e = TopoDS.Edge(e)
        if BRep_Tool.Degenerated_s(e): continue
        c = BRepAdaptor_Curve(e); a, b = c.FirstParameter(), c.LastParameter(); m = xyz(c.Value((a + b) / 2)); k = tuple(np.round([*m, *xyz(c.Value(a))], 5))
        if k in seen: continue
        seen.add(k); d = dict(type='other', mid=m, a=xyz(c.Value(a)), b=xyz(c.Value(b)), pts=pts_of_curve(c))
        if c.GetType() == CT.GeomAbs_Circle: q = c.Circle(); d.update(type='circle', c=xyz(q.Location()), r=q.Radius(), ax=xyz(q.Axis().Direction()), span=abs(b - a))
        elif c.GetType() == CT.GeomAbs_Line: d.update(type='line', dir=unit(d['b'] - d['a']))
        out.append(d)
    return out

def list_faces(shape):
    out = []
    for f in explore(shape, SE.TopAbs_FACE):
        f = TopoDS.Face(f); s = BRepAdaptor_Surface(f); u0, u1, v0, v1 = s.FirstUParameter(), s.LastUParameter(), s.FirstVParameter(), s.LastVParameter()
        flip = -1 if f.Orientation() == TO.TopAbs_REVERSED else 1; t = s.GetType()
        edge = [pts_of_curve(BRepAdaptor_Curve(TopoDS.Edge(e)), .05, .3) for e in explore(f, SE.TopAbs_EDGE) if not BRep_Tool.Degenerated_s(TopoDS.Edge(e))]
        d = dict(type='other', pts=np.concatenate(edge) if edge else np.zeros((0, 3)))
        P = gp_Pnt(); du = gp_Vec(); dv = gp_Vec(); s.D1((u0 + u1) / 2, (v0 + v1) / 2, P, du, dv); n = np.cross(xyz(du), xyz(dv)) * flip
        d['mid'] = xyz(P); d['n'] = n / (np.linalg.norm(n) or 1)
        if t == SF.GeomAbs_Plane: d['type'] = 'plane'
        elif t in (SF.GeomAbs_Cylinder, SF.GeomAbs_Cone):
            q = s.Cylinder() if t == SF.GeomAbs_Cylinder else s.Cone(); a = q.Axis(); o, ax = xyz(a.Location()), xyz(a.Direction())
            h = (d['pts'] - o) @ ax; rr = np.linalg.norm(d['pts'] - o - np.outer(h, ax), axis=1); m = d['mid'] - o; m = m - ax * (m @ ax)
            d.update(type='cyl' if t == SF.GeomAbs_Cylinder else 'cone', o=o, ax=ax, h=(h.min(), h.max()), r=q.Radius() if t == SF.GeomAbs_Cylinder else rr.max(), r_min=rr.min(), span=abs(u1 - u0), hollow=bool(d['n'] @ m < 0))
        out.append(d)
    return out

# ------------------------------------------------------------------ model
class Model:
    def __init__(s, step, cache, motions=(), groups=None):
        s.step = step; s.cache = cache; raw = open(step, 'rb').read(); s.key = hashlib.sha1(raw).hexdigest()[:12]
        s.stamp = time.strftime('%Y-%m-%d %H:%M', time.localtime(os.path.getmtime(step))); s.groups = groups or {}; s.motions = list(motions); s.deadline = None
        d = os.path.join(cache, 'step_' + s.key); idx = os.path.join(d, 'index.json')
        if not os.path.exists(idx): s._read(d, idx)
        s.home = []; loc = {}
        for r in json.load(open(idx, encoding='utf8')):
            if r['file'] not in loc: sh = TopoDS_Shape(); BinTools.Read_s(sh, os.path.join(d, r['file'])); loc[r['file']] = sh
            s.home.append(Inst(r['id'], r['name'], loc[r['file']]))
        s.byid = {i.id: i for i in s.home}
    def _read(s, d, idx):
        os.makedirs(d, exist_ok=True); doc = TDocStd_Document(TCollection_ExtendedString('d')); r = STEPCAFControl_Reader(); r.SetNameMode(True); r.SetColorMode(True)
        r.ReadFile(s.step); r.Transfer(doc); T = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main()); out = []
        def nm(l): a = TDataStd_Name(); return a.Get().ToExtString() if l.FindAttribute(TDataStd_Name.GetID_s(), a) else 'part'
        def walk(l, L):
            ref = TDF_Label(); q = ref if ST.GetReferredShape_s(l, ref) else l
            if q is ref: L = L.Multiplied(ST.GetLocation_s(l))
            sub = Sequence_TDF_Label(); ST.GetComponents_s(q, sub)
            if sub.Length():
                for i in range(1, sub.Length() + 1): walk(sub.Value(i), L)
            else: out.append((nm(q), ST.GetShape_s(q).Moved(L)))
        free = Sequence_TDF_Label(); T.GetFreeShapes(free)
        for i in range(1, free.Length() + 1): walk(free.Value(i), TopLoc_Location())
        tot = {}; cnt = {}; rows = []
        for n, _ in out: tot[n] = tot.get(n, 0) + 1
        for k, (n, sh) in enumerate(out):
            cnt[n] = cnt.get(n, 0) + 1; f = '%03d.bin' % k; BinTools.Write_s(sh, os.path.join(d, f)); rows.append(dict(id=n if tot[n] == 1 else '%s#%d' % (n, cnt[n]), name=n, file=f))
        json.dump(rows, open(idx, 'w', encoding='utf8'))
    def ids(s, spec, hide=()):
        """Names, wildcard patterns, unique ids or group names -> list of ids, in STEP order."""
        def one(p):
            if p in s.groups: return set().union(*[one(q) for q in s.groups[p]])
            if p in s.byid: return {p}
            r = {i.id for i in s.home if i.name == p or fnmatch.fnmatchcase(i.name, p) or fnmatch.fnmatchcase(i.id, p)}
            if not r: raise KeyError('no part called %r in the STEP' % p)
            return r
        spec = [spec] if isinstance(spec, str) else list(spec); hide = [hide] if isinstance(hide, str) else list(hide)
        a = set().union(*[one(p) for p in spec]) - (set().union(*[one(p) for p in hide]) if hide else set()); return [i.id for i in s.home if i.id in a]
    def placement(s, id, pose=None, shift=None):
        """4x4 matrix that brings a part from its home place into a pose {'tilt':35,'pan':20}; `shift` = {part: (dx,dy,dz)} for exploded views."""
        M = np.eye(4)
        for m in s.motions:                                       # listed from the outermost joint (nearest the desk) to the innermost
            if pose and pose.get(m['name']) and id in s.ids(m['parts']):
                p, a = s.axis(m); M = M @ rot(p, a, math.radians(pose[m['name']]))
        for k, v in (shift or {}).items():
            if id in s.ids(k): T = np.eye(4); T[:3, 3] = v; M = T @ M
        return M
    def axis(s, m): g = m['axis'].get(s); a = g.ax; return g.p, a if a @ vec(m['about']) > 0 else -a       # a joint's axis, pointing the way that makes a right-handed turn positive
    def posed(s, ids, pose=None, shift=None): return [s.byid[i].moved(s.placement(i, pose, shift)) for i in ids]
    # -------------------------------------------------------------- hidden lines
    def view(s, ids, d, up, pose=None, shift=None, cut=None, whole=(), hidden=True, smooth=False, turn=None):
        """Projected polylines per part: {'v','h' sharp edges seen/hidden, 'o','oh' outlines, 's' smooth}, and cut faces.
        cut = (point, ) plane facing the viewer; everything in front of it is removed except the `whole` parts."""
        insts = s.posed(ids, pose, shift)
        if turn is not None: insts = [i.moved(turn) for i in insts]
        k = hashlib.sha1(pickle.dumps((VER, s.key, [(i.id, np.round(i.M, 7).tolist()) for i in insts], np.round(d, 9).tolist(), np.round(up, 9).tolist(), None if cut is None else round(float(cut), 6), sorted(whole), hidden, smooth))).hexdigest()[:20]
        f = os.path.join(s.cache, 'view_%s.pkl' % k)
        if os.path.exists(f): return pickle.load(open(f, 'rb'))
        if s.deadline and time.time() > s.deadline: raise OutOfTime
        t = time.time(); r = hidden_lines(insts, d, up, cut, set(whole), hidden, smooth); pickle.dump(r, open(f + '.tmp', 'wb')); os.replace(f + '.tmp', f)
        print('    computed a view of %d parts in %.1f s' % (len(insts), time.time() - t), flush=True); return r

    def outline(s, ids, pose, d, up, turn=None):
        """Outer contour of some parts seen from d, in view coordinates (used for phantom positions)."""
        insts = s.posed(ids, pose); insts = insts if turn is None else [i.moved(turn) for i in insts]
        k = hashlib.sha1(pickle.dumps((VER, 'outline', s.key, [(i.id, np.round(i.M, 7).tolist()) for i in insts], np.round(d, 9).tolist(), np.round(up, 9).tolist()))).hexdigest()[:20]; f = os.path.join(s.cache, 'outl_%s.pkl' % k)
        if os.path.exists(f): return pickle.load(open(f, 'rb'))
        from shapely.ops import unary_union
        d = unit(d); up = unit(up - d * (up @ d)); right = np.cross(up, d); g = unary_union([shadow(*i.mesh, right, up) for i in insts]).buffer(.03).buffer(-.03)
        r = [np.array(p.exterior.coords) for p in getattr(g, 'geoms', [g]) if p.area > .05]; pickle.dump(r, open(f, 'wb')); return r
    def spots(s, v, keys):
        """For each part (or group) the middle of its largest visible patch in a view (its cut face if it is cut), in view coordinates."""
        import cv2; q = v.raw['map']; out = {}
        for key in keys:
            S = set(s.ids(key)); N = [n for n, i in enumerate(q['ids']) if i in S]
            for m in (q['cap'], q['buf']):
                m = np.isin(m, N).astype(np.uint8); m = cv2.morphologyEx(np.pad(m, 2), cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8)); D = cv2.distanceTransform(m, cv2.DIST_L2, 5)
                if D.max() * q['px'] * v.scale < (.55 if m.size and key not in out else 0) and m is not q['buf']: big = False
                else: big = True
                if m.sum() < 3: continue
                y, x = np.unravel_index(D.argmax(), D.shape); p = q['o'] + (np.array([x, y]) - 1.5) * q['px']
                if big or key not in out: out[key] = p
                if big: break
        return out

def rot(p, ax, a):
    x, y, z = unit(ax); c, q = math.cos(a), math.sin(a); C = 1 - c
    R = np.array([[c+x*x*C, x*y*C-z*q, x*z*C+y*q], [y*x*C+z*q, c+y*y*C, y*z*C-x*q], [z*x*C-y*q, z*y*C+x*q, c+z*z*C]]); M = np.eye(4); M[:3, :3] = R; M[:3, 3] = np.asarray(p) - R @ np.asarray(p); return M

def hidden_lines(insts, d, up, cut=None, whole=(), hidden=True, smooth=False):
    d = unit(d); up = unit(up - d * (up @ d)); right = np.cross(up, d); caps = {}; keep = []
    if cut is not None: cut = float(cut) - .004                   # a ball cut exactly through its middle would get a false full-circle outline
    for i in insts:
        sh = i.shape
        if cut is not None:
            lo, hi = i.rough; c = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]) @ d
            if c.min() >= cut - 1e-6: continue                    # all of it is in front of the plane
            if c.max() > cut + 1e-6 and i.id not in whole:        # `whole` parts are shown uncut, but only where the plane goes through them
                R = 1000.; o = d * cut - right * R - up * R; box = BRepPrimAPI_MakeBox(gp_Ax2(gp_Pnt(*o), gp_Dir(*d), gp_Dir(*right)), 2*R, 2*R, R).Shape()
                q = BRepAlgoAPI_Cut(sh, box); q.Build()
                if q.IsDone() and not q.Shape().IsNull(): sh = q.Shape()
                else: print('    ! could not cut', i.id)
                if not any(True for _ in explore(sh, SE.TopAbs_FACE)): continue
                caps[i.id] = cap_faces(sh, d, cut, right, up)
        keep.append((i.id, sh))
    out = {id: {k: [] for k in ('v', 'o') + (('h', 'oh') if hidden else ()) + (('s',) if smooth else ())} for id, _ in keep}; algo = {}
    for team in teams(keep, d, right, up, hidden):                # parts that never overlap in this view are worked out apart from each other: same lines, far quicker
        h = HLRBRep_Algo()
        for id, sh in team: h.Add(sh)
        h.Projector(HLRAlgo_Projector(gp_Ax2(gp_Pnt(0, 0, 0), gp_Dir(*d), gp_Dir(*right)))); h.Update(); h.Hide(); H = HLRBRep_HLRToShape(h); algo.update({id: H for id, _ in team})
    for id, sh in keep:
        r = {}
        if id not in algo: continue
        H = algo[id]
        want = [('v', H.VCompound), ('o', H.OutLineVCompound)] + ([('h', H.HCompound), ('oh', H.OutLineHCompound)] if hidden else []) + ([('s', H.Rg1LineVCompound)] if smooth else [])
        for k, f in want:
            c = f(sh); r[k] = []
            if c is None or c.IsNull(): continue
            BRepLib.BuildCurves3d_s(c)
            for e in explore(c, SE.TopAbs_EDGE):
                try: p = pts_of_curve(BRepAdaptor_Curve(TopoDS.Edge(e)))[:, :2]
                except Exception: continue
                if len(p) > 1 and np.abs(p - p[0]).max() > 1e-4: r[k].append(p)
        out[id] = r
    return dict(lines=out, caps=caps, map=tidy(keep, out, caps, d, right, up))

def teams(keep, d, right, up, hidden):
    """Splits the parts of a view into groups that do not overlap on paper. If only seen lines are wanted, parts that are fully covered are left out."""
    import shapely
    if len(keep) < 6: return [keep]
    M = [mesh_of(sh, .05, .25) for _, sh in keep]; U = [shadow(P, T, right, up).buffer(.3) for P, T in M]; N = len(keep); use = set(range(N))
    if not hidden:
        Q = np.concatenate([np.stack([P @ right, P @ up], 1) for P, _ in M]); o = Q.min(0) - .5; px = .25; W = ((Q.max(0) - o) / px).astype(int) + 4; Z = np.full((W[1], W[0]), -1e9); I = np.full((W[1], W[0]), -1, np.int32)
        for n, (P, T) in enumerate(M):                            # depth picture with .25 mm dots, each triangle filled exactly
            X = np.stack([P @ right, P @ up], 1); D = P @ d
            for t in T:
                a, b, c = X[t]; lo = np.maximum(np.floor((np.minimum(np.minimum(a, b), c) - o) / px).astype(int), 0); hi = np.ceil((np.maximum(np.maximum(a, b), c) - o) / px).astype(int) + 1; ar = (b[0]-a[0])*(c[1]-a[1]) - (b[1]-a[1])*(c[0]-a[0])
                if abs(ar) < 1e-9: continue
                x = o[0] + (np.arange(lo[0], hi[0]) + .5) * px; y = o[1] + (np.arange(lo[1], hi[1]) + .5) * px; x, y = np.meshgrid(x, y); u = ((x-a[0])*(c[1]-a[1]) - (y-a[1])*(c[0]-a[0])) / ar; v = ((b[0]-a[0])*(y-a[1]) - (b[1]-a[1])*(x-a[0])) / ar; m = (u >= 0) & (v >= 0) & (u + v <= 1)
                if not m.any(): continue
                z = D[t[0]] + u * (D[t[1]] - D[t[0]]) + v * (D[t[2]] - D[t[0]]); w = (slice(lo[1], hi[1]), slice(lo[0], hi[0])); m &= z > Z[w][:m.shape[0], :m.shape[1]] + 1e-4; Z[w][m] = z[m]; I[w][m] = n
        see = np.bincount(I[I >= 0], minlength=N); use = {n for n in range(N) if see[n] > 0 or U[n].area < 4}
    left = sorted(use); out = []
    while left:
        g = [left.pop(0)]; k = 0
        while k < len(g):
            near = [n for n in left if U[g[k]].intersects(U[n])]; g += near; left = [n for n in left if n not in near]; k += 1
        out.append([keep[n] for n in sorted(g)])
    print('    %d parts, %d left out as fully covered, %d groups' % (N, N - len(use), len(out)), flush=True); return out

def shadow(P, T, right, up):
    """Union of the projected triangles: the exact area a part covers in a view."""
    import shapely
    q = np.stack([P @ right, P @ up], 1)[T]; a = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]) if False else (q[:, 1, 0] - q[:, 0, 0]) * (q[:, 2, 1] - q[:, 0, 1]) - (q[:, 2, 0] - q[:, 0, 0]) * (q[:, 1, 1] - q[:, 0, 1]); q = q[a > 1e-7]
    return shapely.union_all(shapely.polygons(q), grid_size=1e-4).buffer(.02).buffer(-.02)

def tidy(keep, out, caps, d, right, up):
    """Which part is seen where (coarse picture), and repair of the two weak spots of the exact algorithm: gaps where a flat
    face is seen exactly edge-on, and outlines that leave their own part. Adds the closed gaps to out[id]['f']."""
    import cv2, shapely
    from shapely.geometry import LineString, MultiLineString
    M = [mesh_of(sh, .05, .25) for _, sh in keep]; rng = np.random.default_rng(2); Q = np.concatenate([np.stack([P @ right, P @ up], 1) for P, _ in M]); lo, hi = Q.min(0), Q.max(0); px = max(.12, float((hi - lo).max()) / 480); o = lo - 2 * px; W = ((hi - o) / px).astype(int) + 4; X = []; Z = []; I = []
    for n, (P, T) in enumerate(M):
        q = P[T]; c = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]); ar = np.abs(c @ d) / 2 + np.linalg.norm(c, axis=1) * .05; m = int(min(ar.sum() * 5 / px ** 2, 2e6)) + 10; t = rng.choice(len(T), m, p=ar / ar.sum()); a, b = rng.random((2, m)); f = a + b > 1; a[f], b[f] = 1 - a[f], 1 - b[f]
        p = q[t, 0] + (q[t, 1] - q[t, 0]) * a[:, None] + (q[t, 2] - q[t, 0]) * b[:, None]; X.append(np.stack([p @ right, p @ up], 1)); Z.append(p @ d); I.append(np.full(m, n))
    X, Z, I = np.concatenate(X), np.concatenate(Z), np.concatenate(I); c = ((X - o) / px).astype(int); k = np.argsort(Z); buf = np.full((W[1], W[0]), -1, np.int16); buf[c[k, 1], c[k, 0]] = I[k]
    cap = np.full_like(buf, -1)
    for n, (id, _) in enumerate(keep):
        for outer, holes in caps.get(id, []):
            m = np.zeros(buf.shape, np.uint8); cv2.fillPoly(m, [np.round((r - o) / px - .5).astype(np.int32) for r in [outer] + holes], 1); cap[(m > 0) & (buf == n)] = n
    have = shapely.union_all([LineString(p) for r in out.values() for k in ('v', 'o') for p in r[k]]).buffer(.16)
    for n, (id, _) in enumerate(keep):
        U = shadow(*M[n], right, up); B = U.buffer(.12); r = out[id]; new = []
        for p in r['o']:
            L = LineString(p)
            if L.difference(B).length < .3: new.append(p); continue
            q = L.intersection(B); new += [np.array(e.coords) for e in getattr(q, 'geoms', [q]) if e.geom_type == 'LineString' and e.length > .05]
        r['o'] = new; r['f'] = []; see = cv2.boxFilter((buf == n).astype(np.float32), -1, (3, 3), normalize=False)
        if not (buf == n).any(): continue
        rings = [q for g in getattr(U, 'geoms', [U]) if g.geom_type == 'Polygon' and g.area > .01 for q in (g.exterior, *g.interiors)]
        for q in rings:
            g = q.difference(have)
            for e in getattr(g, 'geoms', [g]):
                if e.geom_type != 'LineString' or e.length < .3: continue
                p = shapely.segmentize(e, min(px, e.length / 3)); p = np.array(p.coords); j = np.clip(((p - o) / px).astype(int), 0, W - 1); ok = see[j[:, 1], j[:, 0]] >= 2; i = 0
                while i < len(p):
                    if not ok[i]: i += 1; continue
                    z = i
                    while z + 1 < len(p) and ok[z + 1]: z += 1
                    if z > i and np.hypot(*np.diff(p[i:z+1], axis=0).T).sum() > .3:
                        a, b = p[i] + (p[i] - p[i+1]) / np.hypot(*(p[i] - p[i+1])) * .16, p[z] + (p[z] - p[z-1]) / np.hypot(*(p[z] - p[z-1])) * .16; r['f'].append(np.concatenate([[a], p[i:z+1], [b]]))
                    i = z + 1
    return dict(buf=buf, cap=cap, o=o, px=px, ids=[id for id, _ in keep])

def cap_faces(sh, d, cut, right, up):
    """Outlines of the freshly cut faces, in view coordinates: list of (outer ring, [hole rings])."""
    out = []
    for f in explore(sh, SE.TopAbs_FACE):
        f = TopoDS.Face(f); s = BRepAdaptor_Surface(f)
        if s.GetType() != SF.GeomAbs_Plane: continue
        n = xyz(s.Plane().Axis().Direction())
        if abs(abs(n @ d) - 1) > 1e-6 or abs(xyz(s.Plane().Location()) @ d - cut) > 1e-4: continue
        ow = BRepTools.OuterWire_s(f); rings = []; outer = None
        for w in explore(f, SE.TopAbs_WIRE):
            w = TopoDS.Wire(w); P = []; e = BRepTools_WireExplorer(w, f)
            while e.More():
                ed = e.Current(); p = pts_of_curve(BRepAdaptor_Curve(ed)); p = p[::-1] if ed.Orientation() == TO.TopAbs_REVERSED else p; P.append(p); e.Next()
            if not P: continue
            P = np.concatenate(P); P = np.stack([P @ right, P @ up], 1)
            if w.IsSame(ow): outer = P
            else: rings.append(P)
        if outer is not None and len(outer) > 2: out.append((outer, rings))
    return out

# ------------------------------------------------------------------ picking: every sheet dimension is made from these
class Geo:
    """A picked thing. p = the point that is measured, pts = where an extension line may start, plus r / ax / n / dir if it has them."""
    def __init__(s, p, pts=None, **k): s.p = np.asarray(p, float); s.pts = s.p[None] if pts is None or not len(pts) else np.asarray(pts, float); s.r = s.ax = s.n = s.dir = s.text = None; s.__dict__.update(k)
class Pick:
    """Lazy selection; .get(model, view) finds the geometry in the pose the view shows."""
    def __init__(s, what, part=None, near=None, d=None, n=None, dir=None, k=0, a=None, b=None, f=None): s.__dict__.update(what=what, part=part, near=near, d=d, n=n, dir=dir, k=k, a=a, b=b, f=f)
    def __repr__(s): return s.what + '(' + ', '.join('%s=%r' % (k, v) for k, v in s.__dict__.items() if v is not None and k != 'what') + ')'
    def get(s, m, view=None):
        sub = lambda q: q.get(m, view)
        if s.what == 'pt': return Geo(s.near)
        if s.what == 'mid': a, b = sub(s.a), sub(s.b); return Geo((a.p + b.p) / 2)
        if s.what == 'ln':
            a = sub(s.a).p; b = sub(s.b).p if s.b is not None else a + vec(s.dir); return Geo(b if s.b is not None else a + vec(s.dir) * 1e-3, np.array([a]), dir=unit(b - a), a=a, b=b)
        if s.what == 'quad': g = sub(s.a); return Geo(g.p + vec(s.dir) * g.r, r=g.r)
        if s.what == 'shift': g = sub(s.a); return Geo(g.p + np.asarray(s.near, float), r=g.r, ax=g.ax, n=g.n)
        ids = m.ids(s.part) if s.part is not None else view.ids
        pose, shift = (view.pose, view.shift) if view is not None else (None, None); L = m.posed(ids, pose, shift)
        if view is not None and view.turn is not None: L = [i.moved(view.turn) for i in L]
        near = None if s.near is None else np.array([np.nan if v is None else v for v in s.near], float)
        far = lambda q: 0. if near is None else float(np.sqrt(np.nansum((np.asarray(q) - near) ** 2)))
        def best(C, what):
            if not C: raise LookupError('nothing found for %r' % s)
            C.sort(key=lambda t: t[0]); return C[min(s.k, len(C) - 1)][1]
        if s.what == 'ext':
            u = vec(s.dir); ax = np.argmax(np.abs(u)); P = np.concatenate([i.mesh[0] for i in L]); h = P @ u; top = h.max()
            if abs(abs(u[ax]) - 1) < 1e-9: top = max((i.bbox[1][ax] if u[ax] > 0 else -i.bbox[0][ax]) for i in L)      # exact size, not the mesh's
            Q = P[h > h.max() - .02]; p = Q.mean(0); return Geo(p + u * (top - p @ u), Q, n=u)
        if s.what in ('cir', 'arc'):
            C = [(far(c['c']) + (abs(2 * c['r'] - s.d) if s.d else 0) + (0 if s.n is None else 50 * (1 - abs(c['ax'] @ vec(s.n)))), c) for i in L for c in i.curves if c['type'] == 'circle' and (s.what == 'arc' or c['span'] > 6.2)]
            c = best(C, 'circle'); near_enough(s, 2 * c['r'], C); return Geo(c['c'], c['pts'], r=c['r'], ax=c['ax'], span=c['span'])
        if s.what == 'cyl':
            C = [(max(0., far(axis_near(f, near))) + (abs(2 * f['r'] - s.d) if s.d else 0) + (0 if s.n is None else 50 * (1 - abs(f['ax'] @ vec(s.n)))), f) for i in L for f in i.faces if f['type'] == 'cyl']
            f = best(C, 'cylinder'); near_enough(s, 2 * f['r'], C); a, b = f['o'] + f['ax'] * f['h'][0], f['o'] + f['ax'] * f['h'][1]; return Geo((a + b) / 2, f['pts'], r=f['r'], ax=f['ax'], a=a, b=b, hollow=f['hollow'], mid=f['mid'])
        if s.what == 'pln':
            C = [(face_dist(f, near), f) for i in L for f in i.faces if f['type'] == 'plane' and (s.n is None or f['n'] @ vec(s.n) > .999)]
            f = best(C, 'flat face'); return Geo(f['mid'], f['pts'], n=f['n'])
        if s.what == 'edg':
            C = [(seg_dist(c['a'], c['b'], near) + (0 if s.dir is None else 50 * (1 - abs(c['dir'] @ vec(s.dir)))), c) for i in L for c in i.curves if c['type'] == 'line']
            c = best(C, 'edge'); return Geo(c['mid'], np.array([c['a'], c['b']]), dir=c['dir'], a=c['a'], b=c['b'])
        if s.what == 'vtx':
            C = [(far(q), q) for i in L for c in i.curves for q in (c['a'], c['b'])]; return Geo(best(C, 'corner'))
        if s.what == 'hit':
            o, u = np.asarray(s.near, float), vec(s.dir); W = sorted(w for i in L for w in ray(i.shape, o, u))
            W = [w for j, w in enumerate(W) if j == 0 or w - W[j-1] > 1e-4]
            if len(W) <= s.k: raise LookupError('the ray %r meets the part only %d times' % (s, len(W)))
            return Geo(o + u * W[s.k])
        raise ValueError(s.what)
def near_enough(s, d, C):
    """Stops a pick from quietly taking a different circle than the one that was meant."""
    if s.d and abs(d - s.d) > max(.35, .04 * s.d): raise LookupError('%r found diameter %.2f; the nearest are %s. A circle that is interrupted needs arc().' % (s, d, sorted({round(2 * c['r'], 2) for _, c in C[:12]})))
def axis_near(f, near):
    if near is None: return f['o']
    q = np.where(np.isnan(near), f['mid'], near); h = np.clip((q - f['o']) @ f['ax'], *f['h']); return f['o'] + f['ax'] * h
def face_dist(f, near):
    if near is None: return 0.
    ok = ~np.isnan(near); q = np.where(ok, near, f['mid']); out = np.abs((q - f['mid']) @ f['n']) if ok.all() else 0.; lo, hi = f['pts'].min(0), f['pts'].max(0)
    return out * 3 + float(np.linalg.norm((np.maximum(lo - near, 0) + np.maximum(near - hi, 0))[ok])) + 1e-3 * float(np.linalg.norm((f['mid'] - near)[ok]))
def seg_dist(a, b, near):
    if near is None: return 0.
    ok = ~np.isnan(near); a, b, q = a[ok], b[ok], near[ok]; u = b - a; t = np.clip((q - a) @ u / (u @ u or 1), 0, 1); return float(np.linalg.norm(a + u * t - q) + .001 * np.linalg.norm((a + b) / 2 - q))
def ray(shape, o, u):
    I = IntCurvesFace_ShapeIntersector(); I.Load(shape, 1e-6); I.Perform(gp_Lin(gp_Pnt(*o), gp_Dir(*u)), -1e-6, 1e5); return [I.WParameter(k) for k in range(1, I.NbPnt() + 1)]

# short names used in the sheet files -------------------------------------------------------------------------------
def pt(x, y, z): return Pick('pt', near=(x, y, z))                                      # a fixed point (labels only, never for sizes)
def ext(dir, part=None): return Pick('ext', part, dir=dir)                              # outermost place in a direction
def cir(part=None, near=None, d=None, n=None, k=0): return Pick('cir', part, near, d, n, k=k)       # full circle with its centre nearest to a point; d = about this diameter
def arc(part=None, near=None, d=None, n=None, k=0): return Pick('arc', part, near, d, n, k=k)       # same, but also parts of circles (corner radii)
def cyl(part=None, near=None, d=None, n=None, k=0): return Pick('cyl', part, near, d, n, k=k)       # round face whose axis is nearest to a point
def pln(part=None, near=None, n=None, k=0): return Pick('pln', part, near, n=n, k=k)    # flat face nearest to a point, n = which way it faces
def edg(part=None, near=None, dir=None, k=0): return Pick('edg', part, near, dir=dir, k=k)          # straight edge nearest to a point
def vtx(part=None, near=None, k=0): return Pick('vtx', part, near, k=k)                 # corner nearest to a point
def hit(part, start, dir, k=0): return Pick('hit', part, start, dir=dir, k=k)           # where a ray meets the surface (k = 0 first, 1 second ...): walls, free-form shells
def quad(a, dir): return Pick('quad', a=a, dir=dir)                                     # outermost point of a circle
def ln(a, b): return Pick('ln', a=a, dir=b) if isinstance(b, (str, tuple)) else Pick('ln', a=a, b=b)    # line from a pick to another pick, or in a direction like '+x' (for angles)
def mid(a, b): return Pick('mid', a=a, b=b)
def off(a, x=0, y=0, z=0): return Pick('shift', a=a, near=(x, y, z))                    # a point next to a picked one (labels only)

# ------------------------------------------------------------------ holes and slots
def find_holes(inst, axis, dmax=30., keep=None):
    """All round holes (and slots) of a part whose axis is parallel to `axis`: list of dicts, stepped holes joined into one."""
    ax = vec(axis); C = {}; cones = []; halves = []
    for f in inst.faces:
        if f['type'] not in ('cyl', 'cone') or not f['hollow'] or abs(abs(f['ax'] @ ax) - 1) > 1e-6: continue
        o = f['o'] - ax * (f['o'] @ ax); h = sorted([(f['o'] + f['ax'] * q) @ ax for q in f['h']]); k = tuple(np.round(o, 2) + 0.)
        if f['type'] == 'cone': cones.append((k, o, h, f)); continue
        C.setdefault((k, round(f['r'], 3)), []).append((o, h, f))
    full = {}; W = []
    for (k, r), L in C.items():                                   # same size on the same line but far apart: two holes
        G = []
        for q in sorted(L, key=lambda q: q[1][0]):
            if G and q[1][0] < G[-1][1] + .6: G[-1][0].append(q); G[-1][1] = max(G[-1][1], q[1][1])
            else: G.append([[q], q[1][1]])
        W += [((k, r), g[0]) for g in G]
    for (k, r), L in W:
        span = 0; hs = {}
        for o, h, f in L: hs.setdefault(tuple(np.round(h, 2)), []).append(f['span'])
        if max(sum(v) for v in hs.values()) > 5.9 or sum(f['span'] * (h[1] - h[0]) for _, h, f in L) / (max(h[1] for _, h, _ in L) - min(h[0] for _, h, _ in L)) > 5.0: full.setdefault(k, []).append(dict(r=r, o=L[0][0], lo=min(h[0] for _, h, _ in L), hi=max(h[1] for _, h, _ in L)))
        elif max(sum(v) for v in hs.values()) > 3.6: full.setdefault(k, []).append(dict(r=r, o=L[0][0], lo=min(h[0] for _, h, _ in L), hi=max(h[1] for _, h, _ in L), open=True))      # a hole that runs out into an edge
        elif 2.9 < max(sum(v) for v in hs.values()) < 3.4: halves.append((r, L[0][0], min(h[0] for _, h, _ in L), max(h[1] for _, h, _ in L), L[0][2]['mid']))
    out = []; sets = []
    for k, L in full.items():                                 # holes on one line but in different walls are different holes
        ks = [c for c in cones if c[0] == k]; I = sorted([(q['lo'], q['hi']) for q in L] + [tuple(c[2]) for c in ks]); G = []
        for lo, hi in I:
            if G and lo < G[-1][1] + .6: G[-1][1] = max(G[-1][1], hi)
            else: G.append([lo, hi])
        for lo, hi in G:
            q = [dict(q) for q in L if q['lo'] > lo - .01 and q['hi'] < hi + .01]
            if q: sets.append((k, q, [c for c in ks if c[2][0] > lo - .01 and c[2][1] < hi + .01]))
    for k, L, ks in sets:
        L.sort(key=lambda q: q['r']); m = L[0]
        if 2 * m['r'] > dmax: continue
        o = m['o']; side = np.cross(ax, V(1, 0, 0) if abs(ax[0]) < .9 else V(0, 1, 0)); side = unit(side)
        L = [m] + [q for q in L[1:] if q['r'] < 3.2 * m['r'] and not solid_at(inst.shape, o + side * (m['r'] + q['r']) / 2 + ax * (q['lo'] + q['hi']) / 2)]
        lo, hi = min(q['lo'] for q in L), max(q['hi'] for q in L); cs = [c for c in ks if c[3]['r'] < 3.2 * m['r']]; lo, hi = min([lo] + [c[2][0] for c in cs]), max([hi] + [c[2][1] for c in cs]); b = inst.rough @ np.abs(ax)
        W = ray(inst.shape, o + ax * (min(b) - 50) * 1., ax); W = [w + min(b) - 50 for w in W]
        far = [not [w for w in W if w > m['hi'] - .01], not [w for w in W if w < m['lo'] + .01]]; near = [not [w for w in W if m['hi'] - .01 < w < hi + .4], not [w for w in W if lo - .4 < w < m['lo'] + .01]]      # open to the outside / open into the next space
        out.append(dict(kind='hole', c=o + ax * (m['lo'] + m['hi']) / 2, d=2 * m['r'], lo=lo, hi=hi, mlo=m['lo'], mhi=m['hi'], through=near[0] and near[1], open_up=far[0], open_dn=far[1], near_up=near[0], near_dn=near[1], cut_open=bool(m.get('open')),
                        sink=max([2 * c[3]['r'] for c in cs], default=None), sink_h=[c[2] for c in cs], steps=[(2 * q['r'], q['lo'], q['hi']) for q in L[1:]]))
    used = set(); pairs = []
    for i, a in enumerate(halves):
        for j in range(i + 1, len(halves)):
            b = halves[j]
            if abs(a[0] - b[0]) > .01 or abs(a[2] - b[2]) > .3 or abs(a[3] - b[3]) > .3: continue
            u = b[1] - a[1]; L = np.linalg.norm(u)
            if L < .05 or L > dmax: continue
            u /= L; ma, mb = a[4] - a[1], b[4] - b[1]; ma, mb = ma - ax * (ma @ ax), mb - ax * (mb @ ax); fit = min(-(ma @ u), mb @ u) / a[0]
            if fit >= .7: pairs.append((-round(float(fit), 3), L, i, j, u))
    for _, L, i, j, u in sorted(pairs, key=lambda q: q[:4]):           # ends that face each other squarely first, so that neighbouring slots are not crossed
        if i in used or j in used: continue
        a, b = halves[i], halves[j]; used |= {i, j}; o = (a[1] + b[1]) / 2; W = ray(inst.shape, o + ax * ((inst.rough @ np.abs(ax)).min() - 50), ax)
        out.append(dict(kind='slot', c=o + ax * (a[2] + a[3]) / 2, d=2 * a[0], L=L + 2 * a[0], u=u, lo=a[2], hi=a[3], mlo=a[2], mhi=a[3], through=not [w for w in W if a[2] - .01 < w + (inst.rough @ np.abs(ax)).min() - 50 < a[3] + .01], open_up=True, open_dn=True, near_up=True, near_dn=True, sink=None, steps=[]))
    return [h for h in out if keep is None or keep(h)]

def solid_at(shape, p): c = BRepClass3d_SolidClassifier(shape, gp_Pnt(*[float(v) for v in p]), 1e-6); return c.State() == TS.TopAbs_IN

# ------------------------------------------------------------------ STL print files
def stl_match(inst, path, tol=.15):
    """Finds how the print file lies compared with the assembly. Returns dict(M 4x4 or None, gap, size, volumes)."""
    import trimesh
    m = trimesh.load(path, force='mesh'); P, F = inst.mesh; best = None; Q = np.asarray(m.vertices); rng = np.random.default_rng(1); q = Q[rng.choice(len(Q), min(len(Q), 400), False)]; R = []
    for a in DIRS:
        for b in DIRS:
            x, y = DIRS[a], DIRS[b]
            if abs(x @ y) < .5: R.append(np.stack([x, y, np.cross(x, y)]))
    def frame(X): w, U = np.linalg.eigh(np.cov((X - X.mean(0)).T)); U = U[:, ::-1]; U[:, 2] = np.cross(U[:, 0], U[:, 1]); return U
    for c in sorted([f for f in inst.faces if f['type'] == 'cyl'], key=lambda f: f['r'] * (f['h'][0] - f['h'][1]))[:3]:          # a part that stands slanted in the robot: turn its longest round face upright
        for z in (c['ax'], -c['ax']):
            x = np.cross((0, 0, 1.), z)
            if np.linalg.norm(x) > .01: x = unit(x); R += [np.stack([a, np.cross(z, a), z]) for a in (x, np.cross(z, x), -x, -np.cross(z, x))]
    me = trimesh.Trimesh(P, F, process=False); A, B = frame(me.sample(20000, seed=1)), frame(m.sample(20000, seed=1)); R += [B @ np.diag(f) @ A.T for f in ((1, 1, 1), (1, -1, -1), (-1, 1, -1), (-1, -1, 1))]; T = m.vertices.view(np.ndarray)
    R.sort(key=lambda r: -np.trace(r) - 3 * (r[2, 2] > .999))                                        # try the least turned first
    for r in R:
        X = P @ r.T; lo, hi = X.min(0), X.max(0); e = np.abs((hi - lo) - m.extents).max()
        if e > .6: continue
        t = (m.bounds[0] + m.bounds[1]) / 2 - (lo + hi) / 2; g = float(np.percentile(trimesh.proximity.closest_point(me, (q - t) @ r)[1], 97))
        if best is None or g < best[0] - .02: best = (g, r, t)
        if best[0] < .03: break
    M = None
    if best and best[0] < tol: M = np.eye(4); M[:3, :3] = best[1]; M[:3, 3] = best[2]
    return dict(M=M, gap=best[0] if best else None, size=m.extents.tolist(), stl_volume=float(m.volume), step_volume=inst.volume, watertight=bool(m.is_watertight), bottom=float(m.bounds[0][2]))
