
use hypercube::hypercube::HyperCube;
use hypercube::prf::PRF;

fn main() {
    let key = [0u8; 16];
    let pt = [0u8; 16];
    let cipher = HyperCube::new(key);
    let ct = cipher.encrypt(pt);
    for b in ct { print!("{:02x}", b); }
}
