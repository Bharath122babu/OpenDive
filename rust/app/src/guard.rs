#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Mode { Sensitive, Standard, Controller }
impl Mode {
    pub fn parse(value: &str, platform: &str) -> Self { match value { "sensitive" => Self::Sensitive, "standard" => Self::Standard, "controller" => Self::Controller, _ if platform == "win32" => Self::Standard, _ => Self::Sensitive } }
    pub fn limit(self) -> f64 { match self {Self::Sensitive => 5., Self::Standard => 10., Self::Controller => 16.} }
}
#[derive(Clone, Copy, Debug)]
pub struct Point { pub x: f64, pub y: f64 }
fn distance(a: Point,b: Point) -> f64 {(a.x-b.x).hypot(a.y-b.y)}
pub fn moved_during_action(mode: Mode, expected: Point, current: Point) -> bool { distance(expected,current) > mode.limit() }
pub struct WatchMovement { mode: Mode, state: Option<(Point,Point,f64)> }
impl WatchMovement {
    pub fn new(mode: Mode) -> Self {Self {mode,state:None}}
    pub fn sample(&mut self,p: Point, now_ms: f64) -> bool {
        let Some((origin,anchor,prev)) = self.state else {self.state=Some((p,p,now_ms));return false;};
        let offset=distance(anchor,p);
        if offset > self.mode.limit().max(6.) {return true;}
        if self.mode == Mode::Controller {
            if distance(origin,p)>64. {return true;}
            let allowance=(now_ms-prev).clamp(0.,150.)/40.;
            let fraction=if offset==0. {0.} else {(allowance/offset).min(1.)};
            self.state=Some((origin,Point{x:anchor.x+(p.x-anchor.x)*fraction,y:anchor.y+(p.y-anchor.y)*fraction},now_ms));
        }
        false
    }
}
// Windows exact-target retry, separated from the OS adapter for deterministic replay.
pub fn align_windows_pointer(target: Point,current:Point,mut observed:impl FnMut()->Point,mut move_to:impl FnMut(Point),mode:Option<Mode>)->Result<(), &'static str>{
    let exact=|p:Point|p.x==target.x&&p.y==target.y;
    if exact(current){return Ok(());}
    // The host's callback must convert logical target coordinates to physical pixels.
    move_to(target);let p=observed();if exact(p){return Ok(());}
    if let Some(mode)=mode{if !moved_during_action(mode,target,p){move_to(target);if exact(observed()){return Ok(());}}}
    Err("Paused · The pointer moved off target")
}
pub fn windows_typing(mut held:impl FnMut(u32)->i32)->bool{(8..223).filter(|vk|!(0xc3..=0xda).contains(vk)).any(|vk|held(vk)<0)}
