# 中文 API

本模块仅提供纯 Wang 数据契约和确定性的 Mock 会话，**不会访问系统摄像头、麦克风、扬声器、陀螺仪或申请权限**。

| 类型/API | 契约 |
|---|---|
| DeviceIdentity / SameDevice / IsValidDevice | Provider、Identifier、Generation 完全匹配；换代后旧记录失效。 |
| DevicePermissionLease | 测试 Owner、Device、Serial，Serial=0 表示无效。Grant 只是模拟授权，绝不等于 OS 权限。 |
| DeviceSession / SessionState | 1 已打开、2 运行中、3 暂停、4 已关闭、5 已撤销，0 无效。快照 State 不代表当前权限。 |
| PermissionKind / SessionKind | 有效时返回设备种类：1 摄像头、2 音频输入、3 音频输出、4 陀螺仪，否则返回0。 |
| Open / Start / Pause / Stop / Close | 只允许精确当前会话的合法状态转移；忙碌时 Open 返回无效记录，不影响已经占用的会话。 |
| Revoke / AdvanceGeneration | 立即使旧授权/会话失效；不会自动重新打开、串用或切换设备。 |
| VideoFormat / VideoFrame | 单平面 Gray8、RGBA8、BGRA8，检查行跨度和精确长度，最大64MiB。多平面与 GPU 句柄未实现。 |
| AudioFormat / AudioBlock | PCM16LE/Float32LE 交错样本，8–192kHz、1–8 声道、1–8192 帧，校验实际长度。 |
| GyroscopeSample / IsValidGyroscopeSample / AcceptGyroscopeSample | 右手自然设备坐标：+X 向右、+Y 向上、+Z 向屏幕外；角速度单位 rad/s，不代表姿态；三个分量均有限，时间戳非负、序号为正。仅运行中的第 4 类 Mock 会话接收，拒绝不消耗序号、不保留样本。当前为纯契约，不访问真实传感器；仅下述模拟验证通过。 |
| AcceptVideoFrame / AcceptAudioBlock | 运行中且设备种类正确；序号严格递增、时间戳不倒退。只记录位置，不保留原始数据。 |
| CopyMediaBytes | 需要独立所有权时显式复制，超过64MiB明确拒绝。 |

时间戳仅在同一会话和时钟域内可比；不同设备必须由上层进行时钟校准。设备提供方自行处理真实授权、热插拔、硬件回调退出和缓存租约。禁止未授权的采集、监听、网络发送、文件导出与静默回退。

## 数据所有权

八个公开描述、授权记录和帧载体均采用顶层 readonly 字段 class，而非宽值结构。字段只读不等于 bytes 内容不可变。缓冲/异步场景需显式复制或取得持有权。Mock 所有权校验直接比较标量，不在热路径创建身份对象。

## 验证

当前为公开 MIT 开发检查点。官方 Wang 1.0.10 ARM64 [单次兼容门禁](https://github.com/neko233-com/BlackEngine-MediaDevices/actions/runs/52724754553) 在 private 字段和宽值类型导出处失败，未执行任何测试，不再重复旧版本兼容测试。随后官方 Wang 1.0.11 Linux x64 严格检查及 Source/WBC/Native 各 12 项通过；稳定身份新增谓词另在 Mac ARM64 三种模式各通过 1 项，均为历史模拟证据。

本次陀螺仪契约使用官方 Wang 1.1.0 macOS ARM64（编译器 SHA256 `c91f029a0c06ccb59a06b695a1cb67923c8db8f04a6536876f4df45727f9c72c`、CWANG=0、单 worker）。严格检查 35 个函数、1 个模块、零诊断。3 项新增陀螺仪测试及原有设备种类无效边界的 1 项改动测试，Source/WBC/Native 各 4/4 通过，共 12 次实际执行，无失败/不支持；其他历史测试未重复。仅验证独立暂存的精确源码与原清单，不是已安装依赖消费验收。自有临时文件已清理；未访问真实设备、权限、FFI 或测试吞吐和其他平台。包版本、工具链声明及历史 tag 未改；后续单独验收发布。
