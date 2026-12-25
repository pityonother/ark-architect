// The original glass rooms measure 900 × 1500 cm. Keep a clear central
// approach from the hall. All bases stand directly on the 950 cm deck.
const milk = 115, gold = 113, amber = 118, ice = 54, lagoon = 123
const deep = 58, pearl = 106, blush = 7, mint = 50
const garden = 48119, textile = 48121, orient = 3337

export function salon(side, add) {
  if (side !== 1 && side !== -1) throw new RangeError('Salon side must be +1 or -1')
  const tea = side === 1
  const room = tea ? '东翼 · 临海茶室' : '西翼 · 观星卧房'
  const silk = tea ? [milk, gold, lagoon, pearl] : [deep, gold, ice, pearl]
  const trim = tea ? [mint, gold, milk, ice] : [ice, deep, gold, pearl]
  const glow = tea ? [amber, milk, gold] : [ice, gold, pearl]
  const green = [0, gold, tea ? mint : lagoon]
  const positions = []
  // Plans below are in 300 cm tile units. The backrest of every Garden
  // seat is on its +X side. Reflect seat headings together with the plan.
  function place(zone, n, x, y, scale, yaw, dye, cid = garden) {
    if (!(x >= 4.55 && x <= 7.4 && Math.abs(y) <= 2.4)) throw new RangeError(zone)
    if (positions.some(([a,b]) => Math.hypot(a-x,b-y)*300 < 68))
      throw new Error('Overlapping decoration mounts at ' + x + ', ' + y)
    positions.push([x,y])
    const facing = tea ? yaw : 180 - yaw
    add({ x: x*side, y, z: 950, pitch: 90, yaw: ((facing+540)%360)-180, roll: 0,
      cid, n, scale, dye, tag: 'DecorBox_Small', zone: room + ' · ' + zone })
  }
  const lamp = (x, y, s) => place('琉璃灯', 7, x, y, s, 45, glow, orient)

  // Two glass-wall alcoves, with matching lanterns on the open hall side.
  for (const end of [-1,1]) {
    place('窗景', end === 1 ? 61 : 62, 7.03, end*2.02, end===1 ? .86 : .74, end*12, green)
    place('窗景', end === 1 ? 54 : 52, 4.94, end*2.06, end === 1 ? .92 : 1.35, -end*24, green)
    lamp(4.83, end*.54, .86)
    lamp(7.16, end*.49, .72)
  }

  if (tea) {
    // Reclining tea salon. A 286 cm glass tabletop is framed by a long
    // banquette and two angled armchairs on a pale woven carpet.
    place('茶席', 24, 6.02, 1.43, .65, 90, [lagoon, milk, gold], textile)
    place('茶席', 68, 6.02, 1.11, 1.12, 90, silk)
    place('茶席', 65, 6.02, 1.86, 1.22, 90, silk)
    place('茶席', 66, 5.15, 1.04, .99, 194, trim)
    place('茶席', 66, 6.89, 1.04, .99, -14, trim)
    for (const s of [-1,1]) {
      place('瓶花', s<0 ? 46 : 48, 6.02+s*.73, 1.79, .94, s*22, [milk, blush, gold])
      lamp(6.02+s*.47, 2.26, .74)
    }
    // Four low tatami panels and a lotus at the centre of the reading bay.
    for (const s of [-1,1]) for (const k of [-1,1])
      place('榻榻米', s===k ? 48 : 49, 6.02+s*.36, -1.25+k*.36, .91, 0, [milk, amber, mint], orient)
    place('金莲', 5, 6.02, -1.25, .75, 0, [gold, milk], orient)
    place('摇椅', 67, 4.95, -1.22, .94, 180, silk)
    place('摇椅', 67, 7.08, -1.22, .94, 0, trim)
    place('品茗长椅', 80, 6.02, -2.05, 1.04, -90, silk)
    for (const s of [-1,1]) {
      place('青瓷', 13, 6.02+s*.71, -2.1, 1.02, 0, trim, orient)
      place('茶席绿植', 58, 6.02+s*.67, -.62, .89, 17*s, green)
    }
  } else {
    // Twin chaise beds align with the window. Each has a bedside table.
    // Carpet and ring bases are offset from all other mounts on purpose.
    place('星纱', 24, 6.05, 1.25, .68, 90, [deep, ice, gold], textile)
    for (const s of [-1,1]) {
      place('观星双榻', 69, 6.05+s*.27, 1.41, 1.25, 90, silk)
      place('床头几', 68, 6.05+s*.86, 1.46, .8, 0, trim)
      place('床头花', 48, 6.05+s*.61, 2.11, .90, 32*s, [ice, milk, gold])
      lamp(6.05+s*.97, .94, .61)
    }
    place('镜星', 96, 6.05, 2.27, .3, 0, ice)
    // Star inlay with low bench, hanging chairs and crystal markers.
    place('星轨', 6, 6.02, -1.17, .71, 0, lagoon)
    place('星图', 11, 6.02, -1.41, .39, 18, gold)
    place('观星席', 81, 6.02, -2.14, 1, -90, [deep, gold, ice])
    for (const s of [-1,1]) {
      place('月椅', 67, 6.02+s*1.05, -1.18, .98, s===1 ? 0 : 180, trim)
      place('星芒', 96, 6.02+s*.74, -2.18, .38, s*30, ice)
      place('白瓷绿植', 59, 6.02+s*.59, -.55, .80, s*20, green)
    }
  }
}
