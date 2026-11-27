# studmodel.py — libreria para generar modelos voxel (cajas) para Roblox con rig y animaciones.
# Sale de lo que se hizo con el MonoElegante y el Camion Recolector (2026-11-04). Ver vault: Best Vault/Modelos/.
#
#   1 unidad = 1 stud, ejes Roblox: Y arriba, frente = -Z, derecha del personaje = +X, pivote = centro en el piso.
#   Cada caja pertenece a UN hueso. Los huesos estan alineados al mundo en reposo (formato Bosses_Roblox_Studs/_comun).
#   Rotaciones de las poses en grados (rx, ry, rz) en el marco del padre; q = qY * qX * qZ.
#     rx +  : un miembro que cuelga va hacia ADELANTE (-Z); el torso se echa ATRAS.
#     rz +  : un miembro que cuelga va hacia +X (para el lado L es hacia el cuerpo).  Espejo L<->R: (rx, -ry, -rz).
#     ry +  : gira hacia la IZQUIERDA del personaje (el frente -Z va hacia -X).
#
# Uso tipico (ver plantilla_modelo.py):
#   M = Model("Pajaro"); M.bone("root", None, (0,0,0)); M.box("root", "C1", lo, hi); ...
#   M.clip("Idle", 60, True, fn)        # fn(frame) -> pose {hueso: (rx,ry,rz)}
#   M.check(); M.export("salida")       # JSON (visor) + Data/Clips .luau (Roblox) + blender_build.py
import json, math, os
import numpy as np

S = math.sin; TAU = 2 * math.pi

# ---------------------------------------------------------------- matematica
def quat(rx, ry, rz):
    def q(ax, a):
        h = math.radians(a) / 2; v = [0.0, 0.0, 0.0]; v[ax] = math.sin(h); return v + [math.cos(h)]
    def mul(a, b):
        ax, ay, az, aw = a; bx, by, bz, bw = b
        return [aw*bx + ax*bw + ay*bz - az*by, aw*by - ax*bz + ay*bw + az*bx, aw*bz + ax*by - ay*bx + az*bw, aw*bw - ax*bx - ay*by - az*bz]
    return mul(mul(q(1, ry), q(0, rx)), q(2, rz))
def qmat(q):
    x, y, z, w = q
    return np.array([[1-2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w)], [2*(x*y+z*w), 1-2*(x*x+z*z), 2*(y*z-x*w)], [2*(x*z-y*w), 2*(y*z+x*w), 1-2*(x*x+y*y)]])
def slerp(a, b, t):
    a, b = np.array(a), np.array(b); d = a @ b
    if d < 0: b = -b; d = -d
    if d > 0.9995: r = a + (b - a) * t; return r / np.linalg.norm(r)
    th = math.acos(min(1, d)); return (math.sin((1 - t) * th) * a + math.sin(t * th) * b) / math.sin(th)

# ---------------------------------------------------------------- poses
def ease(t): return t * t * (3 - 2 * t)
def add(a, *bs):
    out = dict(a)
    for b in bs:
        for k, v in b.items():
            o = out.get(k, (0, 0, 0)); out[k] = tuple(o[i] + v[i] for i in range(3))
    return out
def scale(p, k): return {b: tuple(v * k for v in r) for b, r in p.items()}
def blend(a, b, t):
    return {k: tuple(a.get(k, (0, 0, 0))[i] + (b.get(k, (0, 0, 0))[i] - a.get(k, (0, 0, 0))[i]) * t for i in range(3)) for k in set(a) | set(b)}
def seq(keys, f):
    """keys = [(frame, pose), ...] con easing entre cada par (anticipacion -> accion -> asentado)"""
    for i in range(len(keys) - 1):
        if keys[i][0] <= f <= keys[i + 1][0]:
            t = (f - keys[i][0]) / max(1e-9, keys[i + 1][0] - keys[i][0]); return blend(keys[i][1], keys[i + 1][1], ease(t))
    return keys[-1][1]
def mirror(p):
    """pose lado R -> L (y L -> R). Nombres: 'x.R'/'x.L' o 'R.x'/'L.x'. (rx, ry, rz) -> (rx, -ry, -rz)"""
    out = {}
    for b, (x, y, z) in p.items():
        if b.endswith(".R"): nb = b[:-2] + ".L"
        elif b.endswith(".L"): nb = b[:-2] + ".R"
        elif b.startswith("R."): nb = "L." + b[2:]
        elif b.startswith("L."): nb = "R." + b[2:]
        else: nb = b
        out[nb] = (x, -y, -z)
    return out
def tremble(f, amp, bones, k0=0.0):
    """temblor de fuerza (sostener una pose, motor, etc.)"""
    return {b: (amp * S(f * 2.1 + i + k0), 0, amp * 0.8 * S(f * 2.7 + 2 * i + k0)) for i, b in enumerate(bones)}
def hold_window(f, f0, f1):
    """0 fuera de [f0,f1], sube y baja suave adentro (para temblores/respiracion mientras se sostiene)"""
    return math.sin(math.pi * (f - f0) / (f1 - f0)) if f0 < f < f1 else 0.0
def loop_noise(t, comps):
    """ruido irregular que cierra el loop: comps = [(amplitud, frecuencia_entera, fase), ...]"""
    return sum(a * S(TAU * k * t + ph) for a, k, ph in comps)

def fx(type_, bone, start, life, frm, to, size, color="ffffff", opacity=1.0, text=""):
    """evento de VFX para un clip. type_: text | smoke | puff | vortex. from/to: offset en studs desde el hueso (ejes del mundo)"""
    e = {"type": type_, "bone": bone, "start": start, "life": life, "from": list(frm), "to": list(to), "size": list(size), "color": color, "opacity": opacity}
    if text: e["text"] = text
    return e

# ---------------------------------------------------------------- modelo
class Model:
    def __init__(self, name, colors=None, glow=()):
        self.name = name; self.colors = dict(colors or {}); self.glow = list(glow)
        self.bones = []; self.boxes = []; self.owner = {}; self.attach = {}; self.clips = {}; self.fx_bones = set()
    @classmethod
    def from_json(cls, src):
        """carga un modelo del formato JSON (visor / Claude Design / skill). Los static (parts) pasan a un rig de 1 hueso."""
        m = json.load(open(src, encoding="utf-8")) if isinstance(src, str) else src
        if "parts" in m:
            M = cls(m["name"], {}, []); M.bone("root", None, (0, 0, 0)); keys = {}
            for p in m["parts"]:
                k = keys.setdefault(p["c"], "C%d" % len(keys)); M.colors[k] = p["c"]
                if p.get("n") and k not in M.glow: M.glow.append(k)
                r = p.get("ry", 0) or 0; c_, s_ = math.cos(r), math.sin(r)
                M.boxes.append(["root", k, list(p["s"]), list(p["p"]), [c_, 0, -s_], [0, 1, 0], [s_, 0, c_]])
            return M
        M = cls(m["name"], m["colors"], m.get("glow", []))
        for b in m["bones"]: M.bone(b[0], b[1], b[2])
        for bx in m["boxes"]:
            if not isinstance(bx[2], list): bx = [bx[0], bx[1], bx[2:5], bx[5:8], bx[8:11], bx[11:14], bx[14:17]]
            M.boxes.append([bx[0], bx[1], list(bx[2]), list(bx[3]), list(bx[4]), list(bx[5]), list(bx[6])])
        M.attach = dict(m.get("attach", {})); order = m["order"]
        for n, c in m.get("clips", {}).items():
            kd = {k[0]: k for k in c["keys"]}
            def fn(f, kd=kd, order=order):
                k = kd.get(f) or kd[min(kd, key=lambda x: abs(x - f))]
                return {b: tuple(k[1][i * 4: i * 4 + 4]) for i, b in enumerate(order)}
            M.clips[n] = dict(length=c["length"], loop=c.get("loop", False), fn=fn, fx=c.get("fx", []), ground=False, scale_fn=None,
                              markers=c.get("markers", []), step=2, baked=c["keys"], baked_order=order)
        return M
    # -- construccion
    def bone(self, name, parent, head, owner=None):
        self.bones.append([name, parent, [round(float(v), 4) for v in head]]); self.owner[name] = owner; return name
    def box(self, bone, col, lo, hi):
        lo2 = [min(lo[i], hi[i]) for i in range(3)]; hi2 = [max(lo[i], hi[i]) for i in range(3)]
        size = [round(hi2[i] - lo2[i], 4) for i in range(3)]; pos = [round((hi2[i] + lo2[i]) / 2, 4) for i in range(3)]
        assert min(size) > 0, ("caja vacia", bone, lo, hi)
        assert col in self.colors, ("color sin definir", col)
        self.boxes.append([bone, col, size, pos, [1, 0, 0], [0, 1, 0], [0, 0, 1]])
    def pipe(self, bone, axis, a0, a1, c, r=0.6, ring=0.72, step=0.95, rt=0.15, col="M2", rcol="M3"):
        """tubo con anillos a lo largo de un eje (0=x,1=y,2=z); c = centro en los otros dos ejes. Sin solapes."""
        lo_a, hi_a = min(a0, a1), max(a0, a1); o = [i for i in range(3) if i != axis]
        def put(x0, x1, rr, cc):
            lo = [0, 0, 0]; hi = [0, 0, 0]; lo[axis], hi[axis] = x0, x1
            lo[o[0]], hi[o[0]] = c[0] - rr, c[0] + rr; lo[o[1]], hi[o[1]] = c[1] - rr, c[1] + rr
            self.box(bone, cc, lo, hi)
        a = lo_a
        while a < hi_a - 1e-6:
            e = min(hi_a, a + step)
            if e < hi_a - 0.3: put(a, e - rt, r, col); put(e - rt, e, ring, rcol)
            else: put(a, hi_a, r, col); e = hi_a
            a = e
    def stepped_disc(self, bone, col, center, radius, thick_axis, thickness, steps=3):
        """disco/rueda escalonado (sin solapes): bandas a lo largo de uno de los ejes del plano"""
        ax = thick_axis; o = [i for i in range(3) if i != ax]
        bands = []  # (medio-ancho en o[1], medio-alto en o[0]) del centro hacia afuera
        ws = [radius * f for f in (0.38, 0.72, 0.95)][:steps]
        prev = 0.0
        for i, w in enumerate(ws):
            h = [radius * 1.0, radius * 0.77, radius * 0.46][i]   # al girar cabe en ~1.07*radio
            for sg in ((1,) if i == 0 else (-1, 1)):
                lo = [0, 0, 0]; hi = [0, 0, 0]
                lo[ax], hi[ax] = center[ax] - thickness / 2, center[ax] + thickness / 2
                lo[o[0]], hi[o[0]] = center[o[0]] - h, center[o[0]] + h
                if i == 0: lo[o[1]], hi[o[1]] = center[o[1]] - w, center[o[1]] + w
                else: a0, a1 = sorted((center[o[1]] + sg * prev, center[o[1]] + sg * w)); lo[o[1]], hi[o[1]] = a0, a1
                self.box(bone, col, lo, hi)
            prev = w
    def stepped_ball(self, bone, col, center, radius, cols=None):
        """bola escalonada en 3 capas verticales (centro ancho, capas de arriba/abajo mas chicas). cols=(arriba, medio, abajo)"""
        c = center; r = radius; ct, cm, cb = cols or (col, col, col)
        self.box(bone, cm, (c[0] - r, c[1] - 0.45 * r, c[2] - r), (c[0] + r, c[1] + 0.45 * r, c[2] + r))
        self.box(bone, ct, (c[0] - 0.72 * r, c[1] + 0.45 * r, c[2] - 0.72 * r), (c[0] + 0.72 * r, c[1] + 0.85 * r, c[2] + 0.72 * r))
        self.box(bone, cb, (c[0] - 0.72 * r, c[1] - 0.85 * r, c[2] - 0.72 * r), (c[0] + 0.72 * r, c[1] - 0.45 * r, c[2] + 0.72 * r))
        self.box(bone, ct, (c[0] - 0.4 * r, c[1] + 0.85 * r, c[2] - 0.4 * r), (c[0] + 0.4 * r, c[1] + r, c[2] + 0.4 * r))
        self.box(bone, cb, (c[0] - 0.4 * r, c[1] - r, c[2] - 0.4 * r), (c[0] + 0.4 * r, c[1] - 0.85 * r, c[2] + 0.4 * r))
    def plates(self, bone, col, face_axis, face_pos, out_sign, u_range, v_top, lengths, t=0.08, gap=0.04, u_axis=None):
        """pelo/plumas en PLACAS tipo tejas colgando de una cara (largos alternados)."""
        ax = face_axis; ua = u_axis if u_axis is not None else [i for i in range(3) if i not in (ax, 1)][0]
        n = len(lengths); u0, u1 = u_range; w = (u1 - u0 - gap * (n - 1)) / n
        for i, L in enumerate(lengths):
            lo = [0, 0, 0]; hi = [0, 0, 0]
            a0, a1 = sorted((face_pos, face_pos + out_sign * t)); lo[ax], hi[ax] = a0, a1
            lo[ua], hi[ua] = u0 + i * (w + gap), u0 + i * (w + gap) + w
            lo[1], hi[1] = v_top - L, v_top
            self.box(bone, col, lo, hi)
    def attach_point(self, name, bone, pos): self.attach[name] = [bone, [round(float(v), 4) for v in pos]]
    def mark_fx_bone(self, bone): self.fx_bones.add(bone)    # huesos de VFX (ej. burbuja) fuera de los chequeos
    # -- indices
    def _idx(self):
        self.order = [b[0] for b in self.bones]; self.IDX = {b: i for i, b in enumerate(self.order)}
        self.PAR = [self.IDX[b[1]] if b[1] else -1 for b in self.bones]; self.HEAD = [np.array(b[2]) for b in self.bones]
    # -- cinematica
    def fk(self, pose, root=(0, 0, 0), scales=None):
        self._idx(); W = [None] * len(self.bones)
        for i, n in enumerate(self.order):
            v = pose.get(n, (0, 0, 0)); M = np.eye(4); M[:3, :3] = qmat(v) if len(v) == 4 else qmat(quat(*v))
            if scales and n in scales: M[:3, :3] = M[:3, :3] @ np.diag([scales[n]] * 3)
            M[:3, 3] = self.HEAD[i] - (self.HEAD[self.PAR[i]] if self.PAR[i] >= 0 else 0) + (np.array(root) if i == 0 else 0)
            W[i] = M if self.PAR[i] < 0 else W[self.PAR[i]] @ M
        return W
    def point(self, W, bone, p):
        i = self.IDX[bone]; return (W[i] @ np.append(np.array(p) - self.HEAD[i], 1))[:3]
    def obbs(self, pose, root=(0, 0, 0), skip_fx=True):
        W = self.fk(pose, root); out = []
        for bx in self.boxes:
            if skip_fx and bx[0] in self.fx_bones: continue
            i = self.IDX[bx[0]]; G = W[i]; c = np.append(np.array(bx[3]) - self.HEAD[i], 1)
            A = np.array([bx[4], bx[5], bx[6]], float).T
            out.append((bx[0], (G @ c)[:3], G[:3, :3] @ A, np.array(bx[2]) / 2))
        return out
    def lowest(self, pose):
        return min(c[1] - (np.abs(R) @ h)[1] for _, c, R, h in self.obbs(pose))
    # -- clips
    def clip(self, name, length, loop, fn, fxs=None, ground=False, scale_fn=None, markers=None, step=2):
        """fn(frame)->pose. ground=True: pies al piso automatico (sube/baja la raiz segun el punto mas bajo).
        scale_fn(frame)->{hueso: escala uniforme} (opcional, ej. burbuja). markers=[{name, frame, bone}] para el script."""
        self.clips[name] = dict(length=length, loop=loop, fn=fn, fx=fxs or [], ground=ground, scale_fn=scale_fn, markers=markers or [], step=step)
    def _bake(self, c, bones=None):
        self._idx(); bones = bones or self.order
        if c.get("baked") is not None:          # clip importado ya horneado (ej. JSON de Claude Design)
            src = c["baked_order"]; pos = {b: i for i, b in enumerate(src)}; out = []
            for k in c["baked"]:
                v = []
                for b in bones: v += (k[1][pos[b] * 4: pos[b] * 4 + 4] if b in pos else [0, 0, 0, 1])
                v += k[1][len(src) * 4: len(src) * 4 + 3]; kk = [k[0], v]
                if len(k) > 2:
                    s3 = []
                    for b in bones: s3 += (k[2][pos[b] * 3: pos[b] * 3 + 3] if b in pos else [1, 1, 1])
                    kk.append(s3)
                out.append(kk)
            return out
        frames = sorted(set(list(range(0, c["length"] + 1, c["step"])) + [c["length"]]))
        poses = [c["fn"](f) for f in frames]
        roots = [(-self.lowest(p) if c["ground"] else 0.0) for p in poses]
        if c["ground"] and c["loop"] and len(roots) > 2:
            jump = max(abs(roots[i + 1] - roots[i]) for i in range(len(roots) - 1))
            if jump > 0.15:
                n = len(roots) - 1; b = roots[:n]; sm = [sum(b[(i + k) % n] for k in range(-3, 4)) / 7 for i in range(n)]; roots = sm + [sm[0]]
        use_scale = c["scale_fn"] is not None
        keys = []
        for f, p, ry in zip(frames, poses, roots):
            v = []
            for b in bones: v += [round(x, 4) for x in quat(*p.get(b, (0, 0, 0)))]
            v += [0, round(ry, 4), 0]
            k = [f, v]
            if use_scale:
                sc = c["scale_fn"](f); s3 = []
                for b in bones: s = sc.get(b, 1.0); s3 += [round(s, 4)] * 3
                k.append(s3)
            keys.append(k)
        return keys
    # -- chequeos
    def check(self, verbose=True, tol=0.02, allow=()):
        """reposo: solapes y piezas flotantes (debe dar 0/0). Clips: piso (pies) y choques entre huesos no vecinos."""
        self._idx(); E = 0.0015
        rest = self.obbs({}, skip_fx=True)
        ov, fl = _analyze(rest, E)
        rep = {"boxes": len(self.boxes), "bones": len(self.bones), "overlaps": ov, "floating": fl, "size": self.size(), "clips": {}}
        rel = lambda a, b: a == b or self.PAR[self.IDX[a]] == self.IDX[b] or self.PAR[self.IDX[b]] == self.IDX[a]
        for name, c in self.clips.items():
            keys = self._bake(c); low = 9e9; hi_low = -9e9; bad = {}
            for k in keys:
                f = k[0]; pose = c["fn"](f); root = tuple(k[1][-3:])
                B = self.obbs(pose, root); lf = min(cc[1] - (np.abs(R) @ h)[1] for _, cc, R, h in B)
                low = min(low, lf); hi_low = max(hi_low, lf)
                for i in range(len(B)):
                    for j in range(i + 1, len(B)):
                        a, b = B[i], B[j]
                        if rel(a[0], b[0]) or (a[0], b[0]) in allow or (b[0], a[0]) in allow: continue
                        ea = np.abs(a[2]) @ a[3]; eb = np.abs(b[2]) @ b[3]
                        if np.any(np.abs(a[1] - b[1]) > ea + eb - tol): continue
                        if not _sep(a[1:], b[1:], -tol): bad.setdefault((a[0], b[0]), []).append(f)
            rep["clips"][name] = {"lowest": round(low, 3), "lowest_max": round(hi_low, 3), "clashes": {"%s x %s" % k: (v[0], v[-1]) for k, v in bad.items()}}
        if verbose: print(json.dumps(rep, indent=1, ensure_ascii=False))
        return rep
    def size(self):
        B = self.obbs({}, skip_fx=False)
        lo = np.min([c - np.abs(R) @ h for _, c, R, h in B], 0); hi = np.max([c + np.abs(R) @ h for _, c, R, h in B], 0)
        return [round(float(x), 2) for x in (hi - lo)]
    # -- export
    def to_json(self, bones=None, name=None):
        self._idx(); bones = bones or self.order
        clips = {}
        for n, c in self.clips.items():
            clips[n] = {"length": c["length"], "loop": c["loop"], "keys": self._bake(c, bones)}
            if c["fx"]: clips[n]["fx"] = c["fx"]
            if c["markers"]: clips[n]["markers"] = c["markers"]
        return {"name": name or self.name, "fps": 30, "bones": self.bones, "boxes": self.boxes, "colors": self.colors, "glow": self.glow,
                "order": bones, "clips": clips, "attach": self.attach}
    def export(self, outdir, luau=True, blender=True):
        os.makedirs(outdir, exist_ok=True)
        j = self.to_json(); p = os.path.join(outdir, self.name + ".json")
        json.dump(j, open(p, "w"), separators=(",", ":"))
        files = [p]
        if luau: files += export_luau(j, outdir, self.name)
        if blender: open(os.path.join(outdir, "blender_build_%s.py" % self.name), "w").write(blender_script(self.name)); files.append("blender_build_%s.py" % self.name)
        return files

# ---------------------------------------------------------------- chequeo OBB (SAT)
def _sep(a, b, pad):
    (ca, Ra, ha), (cb, Rb, hb) = a, b
    ax = [Ra[:, i] for i in range(3)] + [Rb[:, i] for i in range(3)]
    for i in range(3):
        for j in range(3):
            v = np.cross(Ra[:, i], Rb[:, j]); n = np.linalg.norm(v)
            if n > 1e-6: ax.append(v / n)
    d = cb - ca
    for L in ax:
        ra = sum(ha[k] * abs(Ra[:, k] @ L) for k in range(3)); rb = sum(hb[k] * abs(Rb[:, k] @ L) for k in range(3))
        if abs(d @ L) > ra + rb + pad: return True
    return False
def _analyze(B, E):
    n = len(B); ov = 0; adj = [[] for _ in range(n)]
    for i in range(n):
        for j in range(i + 1, n):
            a, b = B[i], B[j]; ea = np.abs(a[2]) @ a[3]; eb = np.abs(b[2]) @ b[3]
            if np.any(np.abs(a[1] - b[1]) > ea + eb + E): continue
            if not _sep(a[1:], b[1:], -E): ov += 1
            if not _sep(a[1:], b[1:], E): adj[i].append(j); adj[j].append(i)
    low = [i for i, (_, c, R, h) in enumerate(B) if c[1] - (np.abs(R) @ h)[1] <= E]
    seen = set(low); st = list(low)
    while st:
        i = st.pop()
        for j in adj[i]:
            if j not in seen: seen.add(j); st.append(j)
    return ov, n - len(seen)

# ---------------------------------------------------------------- Luau (Roblox)
def _n(v, d=3):
    s = ("%." + str(d) + "f") % v
    if "." in s: s = s.rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s
def _v3(a, d=4): return "Vector3.new(%s, %s, %s)" % tuple(_n(x, d) for x in a)
def _lua(v):
    if isinstance(v, bool): return "true" if v else "false"
    if isinstance(v, (int, float)): return _n(v)
    if isinstance(v, str): return '"%s"' % v
    if isinstance(v, list): return "{" + ", ".join(_lua(x) for x in v) + "}"
    if isinstance(v, dict): return "{" + ", ".join('["%s"] = %s' % (k, _lua(x)) for k, x in v.items()) + "}"
    return "nil"
def export_luau(m, outdir, name):
    L = ["-- %sData (generado con studmodel.py, no editar a mano)" % name, "return {", "\tScale = 1,",
         "\tColors = {" + ", ".join('%s = "%s"' % (k, v) for k, v in m["colors"].items()) + "},",
         "\tGlow = {" + ", ".join("%s = true" % k for k in m.get("glow", [])) + "},", "\tBones = {"]
    for b, p, h in m["bones"]: L.append('\t\t{ "%s", %s, %s },' % (b, '"%s"' % p if p else "nil", _v3(h)))
    L += ["\t},", "\tBoxes = {"]
    for bx in m["boxes"]: L.append('\t\t{ "%s", "%s", %s, %s, %s, %s, %s },' % (bx[0], bx[1], _v3(bx[2]), _v3(bx[3]), _v3(bx[4], 0), _v3(bx[5], 0), _v3(bx[6], 0)))
    L += ["\t},", "\tAttach = {"]
    for k, (b, p) in m.get("attach", {}).items(): L.append('\t\t["%s"] = { "%s", %s },' % (k, b, _v3(p)))
    L += ["\t},", "\tFps = 30,", "}"]
    open(os.path.join(outdir, name + "Data.luau"), "w").write("\n".join(L) + "\n")
    C = ["-- %sClips (30 fps, keys cada 2 frames, lineal). Key = {frame, {qx,qy,qz,qw por hueso..., rootX,rootY,rootZ}, {escala}?}" % name,
         "return {", "\tBones = { " + ", ".join('"%s"' % b for b in m["order"]) + " },",
         "\tLoop = { " + ", ".join("%s = %s" % (k, _lua(bool(c.get("loop")))) for k, c in m["clips"].items()) + " },", "\tClips = {"]
    for cn, c in m["clips"].items():
        C.append("\t\t%s = { Length = %d, Keys = {" % (cn, c["length"]))
        for k in c["keys"]:
            C.append("\t\t\t{%d,{%s}%s}," % (k[0], ",".join(_n(x) for x in k[1]), (",{" + ",".join(_n(x) for x in k[2]) + "}") if len(k) > 2 else ""))
        C.append("\t\t} },")
    C += ["\t},", "\tFx = {"]
    for cn, c in m["clips"].items():
        for e in c.get("fx", []):
            C.append('\t\t{ clip = "%s", type = "%s", text = %s, bone = "%s", start = %d, life = %d, from = %s, to = %s, size = %s, color = "%s", opacity = %s },' % (
                cn, e["type"], _lua(e.get("text", "")), e["bone"], e["start"], e["life"], _lua(e["from"]), _lua(e["to"]), _lua(e["size"]), e.get("color", "ffffff"), _n(e.get("opacity", 1))))
    C += ["\t},", "\tMarkers = {"]
    for cn, c in m["clips"].items():
        for mk in c.get("markers", []): C.append('\t\t{ clip = "%s", name = "%s", frame = %d, bone = "%s" },' % (cn, mk["name"], mk["frame"], mk["bone"]))
    C += ["\t},", "}"]
    open(os.path.join(outdir, name + "Clips.luau"), "w").write("\n".join(C) + "\n")
    sizes = {f: os.path.getsize(os.path.join(outdir, f)) for f in (name + "Data.luau", name + "Clips.luau")}
    for f, s in sizes.items():
        if s > 195000: print("OJO: %s pesa %d (limite Script.Source 200000): partir los clips" % (f, s))
    return list(sizes)

# ---------------------------------------------------------------- Blender
def blender_script(name):
    """script para pegar en execute_blender_code: lee <carpeta>/<name>.json y arma coleccion + armature + acciones + .glb/.blend"""
    return r'''import bpy, json, os
from mathutils import Matrix, Vector, Quaternion
D = r"%%FOLDER%%"            # <- folder that holds <NAME>.json on the computer running Blender
NAME = "%s"
m = json.load(open(os.path.join(D, NAME + ".json")))
Mx = Matrix(((-1, 0, 0), (0, 0, 1), (0, 1, 0)))   # Roblox (x,y,z) -> Blender (-x, z, y)
V = lambda p: Mx @ Vector(p)
col = bpy.data.collections.get(NAME) or bpy.data.collections.new(NAME)
if col.name not in bpy.context.scene.collection.children: bpy.context.scene.collection.children.link(col)
for o in list(col.objects): bpy.data.objects.remove(o, do_unlink=True)
pre = NAME[:6] + "_"
for a in [a for a in bpy.data.actions if a.name.startswith(pre)]: bpy.data.actions.remove(a)
if bpy.context.object and bpy.context.object.mode != 'OBJECT': bpy.ops.object.mode_set(mode='OBJECT')
ad = bpy.data.armatures.new(pre + "Rig"); arm = bpy.data.objects.new(pre + "Rig", ad); col.objects.link(arm)
for o in bpy.context.selected_objects: o.select_set(False)
bpy.context.view_layer.objects.active = arm; arm.select_set(True)
bpy.ops.object.mode_set(mode='EDIT')
for n, par, h in m['bones']:
    b = ad.edit_bones.new(n); b.head = V(h); b.tail = V(h) + Vector((0, 0, 0.3)); b.roll = 0
    if par: b.parent = ad.edit_bones[par]
bpy.ops.object.mode_set(mode='OBJECT')
glow = set(m.get('glow', []))
def mat(hx, neon):
    nm = "SM_" + hx + ("_n" if neon else "")
    mt = bpy.data.materials.get(nm)
    if not mt:
        mt = bpy.data.materials.new(nm); mt.use_nodes = True
        c = [int(hx[i:i+2], 16) / 255 for i in (0, 2, 4)]; c = [(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4) for x in c]
        bs = mt.node_tree.nodes["Principled BSDF"]; bs.inputs["Base Color"].default_value = c + [1]; bs.inputs["Roughness"].default_value = 0.7
        if neon: bs.inputs["Emission Color"].default_value = c + [1]; bs.inputs["Emission Strength"].default_value = 3
        mt.diffuse_color = c + [1]
    return mt
cube = bpy.data.meshes.get("SM_unitcube")
if not cube:
    import bmesh; cube = bpy.data.meshes.new("SM_unitcube"); bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1); bm.to_mesh(cube); bm.free()
for i, b in enumerate(m['boxes']):
    d = cube.copy(); d.materials.clear(); d.materials.append(mat(m['colors'][b[1]], b[1] in glow))
    o = bpy.data.objects.new(pre + "%%03d_%%s" %% (i, b[0]), d); col.objects.link(o)
    o.parent = arm; o.parent_type = 'BONE'; o.parent_bone = b[0]
    A = Matrix((b[4], b[5], b[6])).transposed(); Rb = (Mx @ A @ Mx.transposed()).to_quaternion()
    o.matrix_world = Matrix.LocRotScale(V(b[3]), Rb, Vector((b[2][0], b[2][2], b[2][1])))
order = m['order']; n4 = len(order) * 4
Bm = {bn: ad.bones[bn].matrix_local.to_3x3() for bn in order}
for pb in arm.pose.bones: pb.rotation_mode = 'QUATERNION'
arm.animation_data_create(); adt = arm.animation_data
for cname, clip in m['clips'].items():
    act = bpy.data.actions.new(pre + cname); act.use_fake_user = True; adt.action = act
    for k in clip['keys']:
        f, v = k[0], k[1]; sc = k[2] if len(k) > 2 else None
        for bi, bn in enumerate(order):
            qx, qy, qz, qw = v[bi*4:bi*4+4]
            Rb = Mx @ Quaternion((qw, qx, qy, qz)).to_matrix() @ Mx.transposed()
            pb = arm.pose.bones[bn]; pb.rotation_quaternion = (Bm[bn].inverted() @ Rb @ Bm[bn]).to_quaternion()
            pb.keyframe_insert("rotation_quaternion", frame=f + 1)
            if bi == 0: pb.location = Bm[bn].inverted() @ (Mx @ Vector(v[n4:n4+3])); pb.keyframe_insert("location", frame=f + 1)
            if sc and sc[bi*3] != 1: pb.scale = (sc[bi*3],) * 3; pb.keyframe_insert("scale", frame=f + 1)
    try: fcs = list(act.fcurves)
    except Exception: fcs = [fc for l in act.layers for st in l.strips for cb in st.channelbags for fc in cb.fcurves]
    for fc in fcs:
        for kp in fc.keyframe_points: kp.interpolation = 'LINEAR'
for t in list(adt.nla_tracks): adt.nla_tracks.remove(t)
for cname in m['clips']:
    tr = adt.nla_tracks.new(); tr.name = cname; tr.strips.new(cname, 1, bpy.data.actions[pre + cname]); tr.mute = True
adt.action = None
for o in bpy.context.selected_objects: o.select_set(False)
for o in col.objects: o.select_set(True)
bpy.context.view_layer.objects.active = arm
bpy.ops.export_scene.gltf(filepath=os.path.join(D, NAME + ".glb"), export_format='GLB', use_selection=True,
                          export_animations=True, export_animation_mode='NLA_TRACKS', export_force_sampling=True)
adt.action = bpy.data.actions[pre + list(m['clips'])[0]]
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(D, NAME + ".blend"), copy=True)
print("ok", len(col.objects), "objetos", list(m['clips']))
''' % name

# ---------------------------------------------------------------- vista rapida (para mirar uno mismo)
def render_views(model, path, pose=None, views=(("Frente", -90, 8), ("Derecha", 0, 8), ("Atras", 90, 8), ("3/4", -45, 22)), extent=None):
    import matplotlib; matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection
    F = [[0, 1, 3, 2], [4, 5, 7, 6], [0, 1, 5, 4], [2, 3, 7, 6], [0, 2, 6, 4], [1, 3, 7, 5]]
    W = model.fk(pose or {}); sz = model.size(); e = extent or max(sz) * 0.6
    fig = plt.figure(figsize=(4.2 * len(views), 4.4))
    for k, (t, az, el) in enumerate(views):
        ax = fig.add_subplot(1, len(views), k + 1, projection="3d"); P = []; C = []
        for b in model.boxes:
            i = model.IDX[b[0]]; h = np.array(b[2]) / 2; c = np.array(b[3]) - model.HEAD[i]; A = np.array([b[4], b[5], b[6]], float).T
            pts = np.array([(W[i] @ np.append(c + A @ np.array([sx * h[0], sy * h[1], sz_ * h[2]]), 1))[:3] for sx in (-1, 1) for sy in (-1, 1) for sz_ in (-1, 1)])
            for fc in F: P.append(pts[fc][:, [0, 2, 1]]); C.append("#" + model.colors[b[1]])
        ax.add_collection3d(Poly3DCollection(P, facecolors=C, edgecolors="#00000030", linewidths=0.3))
        ax.set_xlim(-e, e); ax.set_ylim(-e, e); ax.set_zlim(0, 2 * e); ax.view_init(el, az); ax.set_box_aspect((1, 1, 1)); ax.axis("off"); ax.set_title(t)
    plt.tight_layout(); plt.savefig(path, dpi=70); plt.close(fig)

# ---------------------------------------------------------------- visor HTML (sin instalar nada)
def export_viewer(models, path, template=None):
    """escribe un .html que se abre en cualquier navegador con los modelos adentro (lista de dicts JSON o Model)"""
    template = template or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "viewer", "viewer_template.html")
    data = [m.to_json() if isinstance(m, Model) else m for m in models]
    html = open(template, encoding="utf-8").read()
    js = json.dumps(data, separators=(",", ":")).replace("</", "<\\/")
    html = html.replace("/*MODELS_JSON*/[]/*END*/", js)
    open(path, "w", encoding="utf-8").write(html)
    return path
