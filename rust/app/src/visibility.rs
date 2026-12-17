#[derive(Default)]
pub struct Visibility{parked:bool}
#[derive(Clone,Copy)]
pub struct Bounds{pub x:f64,pub y:f64,pub width:f64,pub height:f64}
impl Visibility{
    // Return whether host should hide the window; never hides a focused window.
    pub fn park(&mut self,visible:bool,focused:bool,bounds:Bounds,point:Option<crate::guard::Point>)->bool{
        if !visible||focused{return false;}
        if let Some(p)=point{if p.x<bounds.x||p.y<bounds.y||p.x>=bounds.x+bounds.width||p.y>=bounds.y+bounds.height{return false;}}
        self.parked=true;true
    }
    // Return whether the host should showInactive. User-owned visibility is not altered.
    pub fn restore(&mut self,destroyed:bool,visible:bool)->bool{if !self.parked{return false;}self.parked=false;!destroyed&&!visible}
}
