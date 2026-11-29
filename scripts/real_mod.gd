class_name RealMod
extends SkeletonModifier3D
## Procedural layer over the clips: one arm reaches a world target (door handle) and the head ducks (leaving a low car).

var target: Node3D = null
var reach := 0.0
var side := "L"
var duck := 0.0
var duck_axis := Vector3.RIGHT
var target2: Node3D = null      # second arm (both hands on the steering wheel)
var reach2 := 0.0
var side2 := "R"
var hub := Vector3.ZERO         # world: centre of the steering wheel (palms face it while gripping)
var fwd := Vector3.FORWARD      # world: driver's forward
var up := Vector3.UP
var grip := 0.0                 # how much each arm's hand is gripping the rim (orients the wrist)
var grip2 := 0.0
var _cal := {}


func _swing(sk: Skeleton3D, bone: int, from_dir: Vector3, to_dir: Vector3, k: float) -> void:
	if from_dir.length() < 0.001 or to_dir.length() < 0.001:
		return
	var q := Quaternion(from_dir.normalized(), to_dir.normalized())
	q = Quaternion.IDENTITY.slerp(q, k)
	var par := sk.get_bone_parent(bone)
	var pg := sk.get_bone_global_pose(par).basis.get_rotation_quaternion() if par >= 0 else Quaternion.IDENTITY
	var gg := sk.get_bone_global_pose(bone).basis.get_rotation_quaternion()
	var ng := q * gg
	sk.set_bone_pose_rotation(bone, (pg.inverse() * ng).normalized())


func _process_modification() -> void:
	var sk := get_skeleton()
	if sk == null:
		return
	if duck > 0.001:
		for e in [["spine01", 0.35], ["neck01", 0.8], ["head", 0.9]]:
			var b := sk.find_bone(str(e[0]))
			if b >= 0:
				var q := Quaternion(duck_axis, duck * float(e[1]) * 0.55)
				sk.set_bone_pose_rotation(b, sk.get_bone_pose_rotation(b) * q)
	_reach_arm(sk, side, target, reach)
	_grip_hand(sk, side, target, grip)
	_reach_arm(sk, side2, target2, reach2)
	_grip_hand(sk, side2, target2, grip2)
	for sd in ["L", "R"]:
		var wbi := sk.find_bone("wrist." + sd)
		if wbi >= 0:
			_fingers(sk, sd, wbi, poses[sd])


func _reach_arm(sk: Skeleton3D, side: String, target: Node3D, reach: float) -> void:
	if reach > 0.001 and target != null and target.is_inside_tree():
		var ub := sk.find_bone("upperarm01." + side)
		var lb := sk.find_bone("lowerarm01." + side)
		var hb := sk.find_bone("wrist." + side)
		if ub < 0 or lb < 0 or hb < 0:
			return
		var inv := sk.global_transform.affine_inverse()
		var tp: Vector3 = inv * target.global_position
		var sh := sk.get_bone_global_pose(ub).origin
		var el := sk.get_bone_global_pose(lb).origin
		var wr := sk.get_bone_global_pose(hb).origin
		var l1 := sh.distance_to(el)
		var l2 := el.distance_to(wr)
		var to_t := tp - sh
		var d := clampf(to_t.length(), 0.05, (l1 + l2) * 0.995)
		var dir := to_t.normalized()
		# elbow: law of cosines, bent away from the body (down / outwards)
		var a := (l1 * l1 - l2 * l2 + d * d) / (2.0 * d)
		var h := sqrt(maxf(l1 * l1 - a * a, 0.0))
		var pole := Vector3(-1.0 if side == "L" else 1.0, -0.7, 0.2).normalized()
		pole = (pole - dir * pole.dot(dir)).normalized()
		var el_new := sh + dir * a + pole * h
		_swing(sk, ub, el - sh, el_new - sh, reach)
		# the lower arm moves with its parent: recompute its current direction
		var el2 := sk.get_bone_global_pose(lb).origin
		var wr2 := sk.get_bone_global_pose(hb).origin
		_swing(sk, lb, wr2 - el2, (sh + dir * d) - el2, reach)


## rest-pose finger direction and palm normal of a hand, in the wrist bone's own frame
func _calib(sk: Skeleton3D, side: String, wb: int) -> Array:
	if _cal.has(side):
		return _cal[side]
	var f1 := sk.find_bone("finger1-1." + side)
	var f3 := sk.find_bone("finger3-1." + side)
	var f5 := sk.find_bone("finger5-1." + side)
	if f1 < 0 or f3 < 0 or f5 < 0:
		_cal[side] = []
		return []
	var w := sk.get_bone_global_rest(wb)
	var f := (sk.get_bone_global_rest(f3).origin - w.origin).normalized()
	var sp := (sk.get_bone_global_rest(f5).origin - sk.get_bone_global_rest(f1).origin).normalized()
	var n := f.cross(sp) if side == "R" else sp.cross(f)
	n = (n - f * n.dot(f)).normalized()
	var ib := w.basis.orthonormalized().inverse()
	_cal[side] = [ib * f, ib * n]
	return _cal[side]


func _grip_hand(sk: Skeleton3D, side: String, target: Node3D, k: float) -> void:
	if k < 0.001 or target == null or not target.is_inside_tree():
		return
	var wb := sk.find_bone("wrist." + side)
	if wb < 0:
		return
	var c := _calib(sk, side, wb)
	if c.is_empty():
		return
	var inv := sk.global_transform.affine_inverse().basis
	var cur := sk.get_bone_global_pose(wb).basis.orthonormalized()
	var fc: Vector3 = (cur * (c[0] as Vector3)).normalized()
	var nc: Vector3 = (cur * (c[1] as Vector3)).normalized()
	var nd: Vector3 = (inv * (hub - target.global_position)).normalized()
	var fd: Vector3 = inv * (up * 0.75 + fwd * 0.5)
	fd = (fd - nd * fd.dot(nd)).normalized()
	var bc := _frame(fc, nc)
	var bd := _frame(fd, nd)
	var delta := (bd * bc.inverse()).get_rotation_quaternion()
	delta = Quaternion.IDENTITY.slerp(delta, k)
	var par := sk.get_bone_parent(wb)
	var pg := sk.get_bone_global_pose(par).basis.get_rotation_quaternion()
	var ng := delta * cur.get_rotation_quaternion()
	sk.set_bone_pose_rotation(wb, (pg.inverse() * ng).normalized())


## finger poses: degrees per joint (knuckle, middle, tip) for thumb, index, middle, ring, pinky + sideways spread at the knuckle
const POSES := {
	"relax": {"t": [8, 10, 8], "f": [[14, 22, 14], [20, 28, 16], [24, 32, 18], [28, 34, 20]], "sp": [0, 2, 0, -2, -4], "ts": 0},
	"grip": {"t": [16, 24, 16], "f": [[52, 70, 40], [58, 74, 44], [60, 76, 46], [58, 72, 44]], "sp": [0, 0, 0, 0, 0], "ts": -10},
	"point": {"t": [20, 26, 14], "f": [[0, 2, 0], [78, 92, 60], [82, 96, 62], [84, 98, 64]], "sp": [0, 4, 0, 0, 0], "ts": -6},
	"pinch": {"t": [26, 32, 22], "f": [[44, 50, 34], [46, 62, 42], [50, 66, 44], [54, 70, 46]], "sp": [0, 0, 2, 4, 6], "ts": -22},
}
var poses := {"L": [], "R": []}      # per hand: [[pose name, weight], ...]; weights blend (all 15 finger bones are driven)


func _fingers(sk: Skeleton3D, side: String, wb: int, list: Array) -> void:
	if list.is_empty():
		return
	var c := _calib(sk, side, wb)
	if c.is_empty():
		return
	var wrest := sk.get_bone_global_rest(wb).basis.orthonormalized()
	var f_w: Vector3 = wrest * (c[0] as Vector3)
	var n_w: Vector3 = wrest * (c[1] as Vector3)
	var curl_ax := f_w.cross(n_w).normalized()          # bends fingers toward the palm
	var spread_ax := n_w                                 # swings a finger sideways
	var side_dir := n_w.cross(f_w).normalized()
	var base3 := sk.get_bone_global_rest(sk.find_bone("finger3-1." + side)).origin
	for fi in 5:
		var b1 := sk.find_bone("finger%d-1.%s" % [fi + 1, side])
		if b1 < 0:
			continue
		var out_sign := 1.0
		if fi != 2:
			out_sign = 1.0 if side_dir.dot(sk.get_bone_global_rest(b1).origin - base3) > 0.0 else -1.0
		var sp := 0.0
		var cur := [0.0, 0.0, 0.0]
		for e in list:
			var tbl: Dictionary = POSES[str(e[0])]
			var w := float(e[1])
			if fi == 0:
				for j in 3:
					cur[j] += float((tbl["t"] as Array)[j]) * w
				sp += float(tbl["ts"]) * w
			else:
				for j in 3:
					cur[j] += float(((tbl["f"] as Array)[fi - 1] as Array)[j]) * w
				sp += float((tbl["sp"] as Array)[fi]) * w
		for j in 3:
			var b := sk.find_bone("finger%d-%d.%s" % [fi + 1, j + 1, side])
			if b < 0:
				continue
			var br := sk.get_bone_global_rest(b).basis.orthonormalized().inverse()
			var q := Quaternion((br * curl_ax).normalized(), deg_to_rad(cur[j]))
			if j == 0 and absf(sp) > 0.01:
				q = Quaternion((br * spread_ax).normalized(), deg_to_rad(sp * out_sign)) * q
			sk.set_bone_pose_rotation(b, sk.get_bone_pose_rotation(b) * q)


func _frame(f: Vector3, n: Vector3) -> Basis:
	var fb := f.normalized()
	var nb := (n - fb * n.dot(fb)).normalized()
	return Basis(fb, nb, fb.cross(nb))
