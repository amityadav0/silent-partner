//! Wind-down helper (D-K-3). NEAR refuses DeleteAccount for accounts above ~10 KB of
//! storage, so the vault's code is replaced with this contract, which removes the given
//! storage keys, and then the account is deleted.
//!
//! `clean`: input is a sequence of (u32 little-endian length, key bytes). Only the
//! account itself may call it (predecessor == current account).
#![no_std]

extern "C" {
    fn input(register_id: u64);
    fn read_register(register_id: u64, ptr: u64);
    fn register_len(register_id: u64) -> u64;
    fn current_account_id(register_id: u64);
    fn predecessor_account_id(register_id: u64);
    fn storage_remove(key_len: u64, key_ptr: u64, register_id: u64) -> u64;
    fn panic_utf8(len: u64, ptr: u64) -> !;
}

const MAX: usize = 1 << 20;
static mut BUF: [u8; MAX] = [0; MAX];
static mut ID: [u8; 128] = [0; 128];

fn fail(m: &str) -> ! {
    unsafe { panic_utf8(m.len() as u64, m.as_ptr() as u64) }
}

#[no_mangle]
pub extern "C" fn clean() {
    unsafe {
        current_account_id(0);
        predecessor_account_id(1);
        let (a, b) = (register_len(0) as usize, register_len(1) as usize);
        if a != b || a > 64 {
            fail("only the account itself");
        }
        let id = &raw mut ID;
        read_register(0, (*id).as_mut_ptr() as u64);
        read_register(1, (*id).as_mut_ptr().add(64) as u64);
        if (*id)[..a] != (*id)[64..64 + a] {
            fail("only the account itself");
        }
        input(2);
        let n = register_len(2) as usize;
        if n > MAX {
            fail("input too large");
        }
        let buf = &raw mut BUF;
        read_register(2, (*buf).as_mut_ptr() as u64);
        let mut i = 0;
        while i + 4 <= n {
            let len = u32::from_le_bytes([(*buf)[i], (*buf)[i + 1], (*buf)[i + 2], (*buf)[i + 3]]) as usize;
            i += 4;
            if i + len > n {
                fail("bad input");
            }
            storage_remove(len as u64, (*buf).as_ptr().add(i) as u64, 3);
            i += len;
        }
    }
}

#[panic_handler]
fn panic(_: &core::panic::PanicInfo) -> ! {
    fail("panic")
}
