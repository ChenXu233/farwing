//! Native OS/driver implementations. Product policy belongs to sessions/features.
//! Select the real backend here; no placeholder implementations for future OSes.
#[cfg(target_os = "linux")]
pub(crate) mod linux;
#[cfg(target_os = "linux")]
#[path = "windows/input/keyboard.rs"]
pub(crate) mod keyboard;
#[cfg(windows)]
pub(crate) use windows::input::keyboard;
#[cfg(windows)]
pub(crate) use windows::device_profile;
#[cfg(target_os = "linux")]
pub(crate) use linux::device_profile;

#[cfg(windows)]
pub(crate) mod network;
#[cfg(windows)]
pub(crate) mod windows;
#[cfg(windows)]
pub(crate) use windows::{
    camera, capture, decoder, display, display_hdr, encoder, graphics, source, surface, swapchain,
    transfer, video_shader,
};

/// This installation's platform for registration and direct connections.
#[cfg(windows)]
pub(crate) const PLATFORM: farwing_protocol::Platform = farwing_protocol::Platform::Windows;
#[cfg(target_os = "linux")]
pub(crate) const PLATFORM: farwing_protocol::Platform = farwing_protocol::Platform::Linux;
#[cfg(target_os = "macos")]
pub(crate) const PLATFORM: farwing_protocol::Platform = farwing_protocol::Platform::Macos;
#[cfg(target_os = "android")]
pub(crate) const PLATFORM: farwing_protocol::Platform = farwing_protocol::Platform::Android;

pub(crate) fn display_supports_hdr() -> bool {
    #[cfg(windows)]
    return display_hdr::any_hdr();
    #[cfg(target_os = "linux")]
    return false;
}
