// Conditions recovered from version 101.4's editor symbols and CDOs.
// These are separate paths. Do not combine the larger of their ranges
// into one permission, and never use the height-adjustment slider as reach.
export function groundRule(r,kind){
 const down=r.PlacementFloorCheckZExtent??40,up=r.PlacementFloorCheckZExtentUp??0
 const offset=r.GroundEncroachmentCheckLocationOffset
 const start=offset?.some(v=>v!==0)?offset:[0,0,20]
 const hit=r.bRequiresPlacingOnWall?0:r.PlacementHitLocOffset?.[2]??0
 const compare=kind==='root'&&r.bIsFoundation&&r.bPlacingOnGroundRequiresNoStructure&&
  r.bSnapRequiresPlacementOnGround&&r.bForcePlacingOnGround!==false&&!r.bOnlyFoundationIfSnappedToFoundation&&
  !r.bFoundationRequiresGroundTrace&&!r.bTakeAnythingAsGround&&!r.bAbsoluteTakeAnythingAsGround&&!r.bForcePlacingOnVerticalGround&&start[0]===0&&start[1]===0&&r.PlacementFloorCheckZExtent!=null&&r.PlacementFloorCheckZExtentUp!=null
 const min=Math.max(-600,-down-1-hit),max=Math.min(start[2],up+1-hit)
 return {down,up,compare:!!compare,start:start[2],hit,min,max}
}
export function nativeWindows(rule,mode){
 const {up,down,min,max,compare}=rule
 if(!compare||mode==='snap')return [-down,up]
 if(mode==='free')return [min,max]
 return [Math.max(-down,min),Math.min(up,max)]
}
export function evaluateNative(rule,actor,h,mode='both'){
 const {down,up,compare,hit,start}=rule
 const dz=h-actor
 const snapped=dz>=-down&&dz<=up
 // The un-snapped template path stores hit height as float, adds the float
 // offset unless placing on a wall, and uses an additional +/- 1 tolerance.
 const adjusted=Math.fround(Math.fround(h)+Math.fround(hit))
 const independent=compare?dz>=-600&&dz<=start&&adjusted>=actor-down-1&&adjusted<=actor+up+1:null
 const acceptable=!compare||mode==='snap'?snapped:mode==='free'?independent:snapped&&independent
 return {snapped,independent,acceptable,
  // The extra distance is checked after placement for conditional supports.
  // Report this as evidence only. It must not seed the initial build queue.
  finalWorld:dz>=-down-36&&dz<=up+50,finalBase:dz>=-down&&dz<=up+50}
}
