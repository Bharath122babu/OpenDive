//! Pure layout calculation. Renderer supplies measured dimensions in CSS pixels.
use serde_json::{json, Value};
pub fn label_layout(step: &Value, viewport: &Value, size: &Value) -> Value {
    let n = |v: &Value| v.as_f64().unwrap_or(0.0);
    let (vw, vh) = (n(&viewport["width"]), n(&viewport["height"]));
    let (w,h) = (n(&size["width"]), n(&size["height"]));
    let (x,y) = (n(&step["x"])*vw/1000.0, n(&step["y"])*vh/1000.0);
    let below = y < h+32.0+8.0 && y < vh/2.0;
    let clamp = |v:f64, max:f64| v.min(max-8.0).max(8.0);
    json!({"below":below,"left":clamp(x-w/2.0,vw-w)-x,"top":clamp(if below {y+32.0} else {y-32.0-h},vh-h)-y})
}
pub fn mark_label_layout(bounds: &Value, viewport: &Value) -> Value {
    let n = |v:&Value| v.as_f64().unwrap_or(0.0);
    let (top,bottom,right) = (n(&bounds["top"]),n(&bounds["bottom"]),n(&bounds["right"]));
    json!({"left":(n(&viewport["width"])-right-8.0).min(0.0),"top":if top<0.0 {8.0-top} else {(n(&viewport["height"])-bottom-8.0).min(0.0)}})
}
