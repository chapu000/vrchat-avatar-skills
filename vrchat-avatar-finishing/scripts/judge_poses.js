export const meta = {
  name: 'judge-avatar-poses',
  description: 'One independent judge per pose scores an eight-sided picture sheet of an avatar',
  phases: [{ title: 'Judge', detail: 'one agent per pose' }],
}
// args: { dir: "C:/.../judge/", reference: "stand_still.png", character: "a fox-eared character in a long kimono dress",
//         poses: [{ name: "stand_wave", pass: 85 }, ...], design: "things that are meant to look like that", repeat: 1 }
// Each picture is dir + name + ".png". For scores within 5 points of the pass mark run again with repeat 3: the median counts.
const S = { type: 'object', required: ['score', 'issues', 'summary'], properties: {
  score: { type: 'integer', minimum: 0, maximum: 100 }, summary: { type: 'string' },
  issues: { type: 'array', items: { type: 'object', required: ['views', 'what', 'points_lost', 'kind'], properties: {
    kind: { type: 'string', enum: ['form', 'break'] }, views: { type: 'string' }, what: { type: 'string' }, points_lost: { type: 'integer' } } } } } }
const prompt = p => `You are a strict, fair quality inspector for a VRChat avatar: ${args.character}. Only use the Read tool; do not edit, run or search anything.
Read these two pictures:
1. ${args.dir}${args.reference} : the avatar standing normally (how the clothes, hair and accessories are designed).
2. ${args.dir}${p.name}.png : the avatar in the pose "${p.name}", seen from eight sides, 45 degrees apart (0 deg = front).
Judge picture 2 only for how well body, cloth, hair and accessories hold up in this pose. Go through all eight views one by one. Look for: body parts poking through cloth, cloth cutting through body or other cloth, holes or missing surfaces, spikes, kinks, flat stretched sheets, cloth floating against gravity, parts below the floor, hair tearing apart, wrong looking joints.
Not faults: the pose itself (a frozen frame, feet may be in the air), the background, parts hidden from view${args.design ? ', ' + args.design : ''}.
Score 0-100 as a player who sees this in VRChat at normal distance: 100 flawless; 90 tiny flaws found by looking closely; 80 minor flaws; 65 a flaw most players would notice; 50 clearly broken in some views. Points lost must add up to 100 minus the score. For each issue give the views in degrees, the part and what it looks like. Do not invent faults and do not be lenient. Label each issue "form" when surfaces are intact and nothing overlaps wrongly and the remark is only about shape or feel (flat, puffy, few folds), otherwise "break". Write "what" and "summary" in Japanese.`
const n = args.repeat || 1
const jobs = args.poses.flatMap(p => Array.from({ length: n }, () => p))
const got = await parallel(jobs.map(p => () => agent(prompt(p), { label: p.name, phase: 'Judge', schema: S }).then(x => x && ({ pose: p.name, pass: p.pass, ...x }))))
const mid = a => [...a].sort((x, y) => x.judged - y.judged)[Math.floor((a.length - 1) / 2)]
const out = args.poses.map(p => {
  const r = got.filter(x => x && x.pose === p.name).map(x => ({ ...x, judged: Math.min(100, x.score + x.issues.filter(i => i.kind === 'form').reduce((s, i) => s + i.points_lost, 0)) }))
  if (!r.length) return { pose: p.name, missing: true }
  const m = mid(r)
  return { pose: p.name, pass: p.pass, score: m.judged, with_form: m.score, all: r.map(x => x.judged), judges: r.length, ok: m.judged >= p.pass, near: Math.abs(m.judged - p.pass) <= 5, issues: m.issues.sort((a, b) => b.points_lost - a.points_lost) }
})
const missing = out.filter(x => x.missing).map(x => x.pose)
log(`${out.length - missing.length}/${out.length} poses judged, ${out.filter(x => x.ok).length} passed`)
return { missing, failed: out.filter(x => !x.missing && !x.ok).map(x => x.pose), judge_again_with_3: out.filter(x => x.near && x.judges < 3).map(x => x.pose), results: out }
