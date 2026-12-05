//! Control-channel wire types shared by the transport and the host's
//! recovery bookkeeping. They carry no runtime/UI state.

/// `docs/protocol/rfi-ltr-brief.md` §6.3. Acknowledgements omit `recover`
/// and `request`.
#[derive(Clone, PartialEq, prost::Message)]
pub(crate) struct VideoFeedback {
    /// Media SSRC of the video track.
    #[prost(fixed32, tag = "1")]
    pub(crate) ssrc: u32,
    /// `frame-meta` epoch (0–255).
    #[prost(uint32, tag = "2")]
    pub(crate) epoch: u32,
    /// Newest `frame_id` of the continuously decoded chain in this epoch.
    #[prost(uint32, tag = "3")]
    pub(crate) decoded: u32,
    /// Decoded long-term references still held, newest first (at most 4).
    #[prost(uint32, repeated, packed = "true", tag = "4")]
    pub(crate) ltr: Vec<u32>,
    /// Loss after `decoded` that repair cannot undo: send a recovery frame.
    #[prost(bool, tag = "5")]
    pub(crate) recover: bool,
    /// Recovery request number, one per loss event.
    #[prost(uint32, tag = "6")]
    pub(crate) request: u32,
    /// Browsers, which do not see `frame-meta`: the RTP timestamp of the
    /// newest frame they decoded (fields 2–4 unused); the host resolves what
    /// that frame's dependency chain holds.
    #[prost(fixed32, optional, tag = "7")]
    pub(crate) rtp_timestamp: Option<u32>,
}
/// Where the controller's picture comes from.
#[derive(Clone, PartialEq, Eq, prost::Message)]
pub(crate) struct MediaForward {
    /// Changes with every instruction; the status names it.
    #[prost(uint32, tag = "1")]
    pub(crate) generation: u32,
    /// The forwarding room; empty: directly from the host again.
    #[prost(string, tag = "2")]
    pub(crate) room: String,
    /// `e2ee` or `compatible`.
    #[prost(string, tag = "3")]
    pub(crate) mode: String,
    /// The controller's video tracks and the forwarder tracks they come from.
    #[prost(message, repeated, tag = "4")]
    pub(crate) tracks: Vec<ForwardedTrack>,
    /// The session the controller subscribes with.
    #[prost(string, tag = "5")]
    pub(crate) session: String,
    /// End-to-end mode: the frame key (16-byte AES key, 4-byte salt).
    #[prost(bytes = "vec", tag = "6")]
    pub(crate) key: Vec<u8>,
    #[prost(uint32, tag = "7")]
    pub(crate) key_id: u32,
    /// The forwarder's audio track for this controller; empty: its sound
    /// stays direct (no audio grant).
    #[prost(string, tag = "8")]
    pub(crate) audio: String,
}

#[derive(Clone, PartialEq, Eq, prost::Message)]
pub(crate) struct ForwardedTrack {
    /// The controller's video track index (`video_<index>`).
    #[prost(uint32, tag = "1")]
    pub(crate) index: u32,
    /// The forwarder's track ID.
    #[prost(string, tag = "2")]
    pub(crate) track: String,
}

#[derive(Clone, PartialEq, Eq, prost::Message)]
pub(crate) struct ForwardStatus {
    #[prost(uint32, tag = "1")]
    pub(crate) generation: u32,
    /// Receiving through the forwarder; false: it could not, send directly.
    #[prost(bool, tag = "2")]
    pub(crate) receiving: bool,
    #[prost(string, tag = "3")]
    pub(crate) error: String,
}
