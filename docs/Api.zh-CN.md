# 中文 API

本模块仅提供纯 Wang 数据契约和确定性的 Mock 会话，**不会访问系统摄像头、麦克风、扬声器或申请权限**。

| 类型/API | 契约 |
|---|---|
| DeviceIdentity / SameDevice / IsValidDevice | Provider、Identifier、Generation 完全匹配；换代后旧记录失效。 |
| DevicePermissionLease | 测试 Owner、Device、Serial，Serial=0 表示无效。Grant 只是模拟授权，绝不等于 OS 权限。 |
| DeviceSession / SessionState | 1 已打开、2 运行中、3 暂停、4 已关闭、5 已撤销，0 无效。快照 State 不代表当前权限。 |
| PermissionKind / SessionKind | 有效时返回设备种类：1 摄像头、2 音频输入、3 音频输出，否则返回0。 |
| Open / Start / Pause / Stop / Close | 只允许精确当前会话的合法状态转移；忙碌时 Open 返回无效记录，不影响已经占用的会话。 |
| Revoke / AdvanceGeneration | 立即使旧授权/会话失效；不会自动重新打开、串用或切换设备。 |
| VideoFormat / VideoFrame | 单平面 Gray8、RGBA8、BGRA8，检查行跨度和精确长度，最大64MiB。多平面与 GPU 句柄未实现。 |
| AudioFormat / AudioBlock | PCM16LE/Float32LE 交错样本，8–192kHz、1–8 声道、1–8192 帧，校验实际长度。 |
| AcceptVideoFrame / AcceptAudioBlock | 运行中且设备种类正确；序号严格递增、时间戳不倒退。只记录位置，不保留原始数据。 |
| CopyMediaBytes | 需要独立所有权时显式复制，超过64MiB明确拒绝。 |

时间戳仅在同一会话和时钟域内可比；不同设备必须由上层进行时钟校准。设备提供方自行处理真实授权、热插拔、硬件回调退出和缓存租约。禁止未授权的采集、监听、网络发送、文件导出与静默回退。

## 验证

当前为公开 MIT 开发检查点，尚未使用正式新版本 Wang 编译或运行。12 个小样本覆盖身份、会话、拒绝、格式边界、时间戳和显式复制；不能代替真实平台设备测试。
