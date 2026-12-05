//! Shared description of a device wallpaper image.
//!
//! The application owns the bounded cache and texture upload; this type only
//! names the device image so session progress does not depend on the UI cache.

#[derive(Clone, PartialEq, Eq, serde::Serialize, serde::Deserialize)]
pub(crate) struct Source {
    pub device_id: String,
    pub url: String,
}

impl Source {
    pub fn new(device_id: &str, url: &str) -> Self {
        Self {
            device_id: device_id.into(),
            url: url.into(),
        }
    }
}

impl std::fmt::Debug for Source {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.debug_struct("WallpaperSource").finish_non_exhaustive()
    }
}
