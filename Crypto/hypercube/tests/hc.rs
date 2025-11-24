use hypercube::hypercube::HyperCube;
use hypercube::prf::PRF;

#[test]
fn print_example_cipher() {
    let key = [0u8; 16];
    let pt = [0u8; 16];
    let cipher = HyperCube::new(key);
    let ct = cipher.encrypt(pt);
    println!("key=00.. pt=00.. ct={:02x?}", ct);
}
