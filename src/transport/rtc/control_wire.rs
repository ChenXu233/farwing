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
