# Morpho · 机械蓝闪蝶

[![蓝绿色的机械蝶停在深色表芯上，金色翅脉之间的鳞片随角度变色](../../docs/images/morpho-4k.webp)](../../docs/images/morpho-4k.webp?raw=true)

[下载 Blender 工程](morpho.blend?raw=true) · [查看建模脚本](morpho.py) · [下载 4 秒原片](../../docs/media/morpho.mp4?raw=true) · [返回项目首页](../../README.md)

用 Blender 5.3.1 打开 `morpho.blend`。默认从相机视角进入，按空格播放，按 `F12` 渲染当前帧。想拆开看，可以在右上角的大纲视图里依次隐藏前翼、后翼和表盘。工程里的模型、材质和动画都能直接编辑。

## 翅膀

![单一灰色材质下的翅脉、镂空翼缘、摆轮和表盘](../../docs/images/morpho-clay.webp)

每片前翼有 6,577 枚鳞片，每片后翼有 3,508 枚。脚本沿着弯曲的翅脉铺一行鳞片，翅面越宽，这一行就越长。每枚鳞片的末端稍稍翘起，角度各有不同。转动相机时，反光会从一片移到下一片。

左右翼共享网格，各有独立的旋转轴。后翼比前翼慢约 3 帧。时间线播放第 1 到 120 帧，第 121 帧回到起始姿态，循环时跳过这个重复的端点。

## 摆轮

![从侧上方看摆轮、红宝石、游丝和两翼根部的叠片](../../docs/images/morpho-detail.webp)

胸口的摆轮在 4 秒内往复 9 次。下方的拨叉跟着摆动，底盘齿轮按齿数和辐条的对称周期回到同一画面。这些机械运动由关键帧控制。

## 从脚本重建

在有 Blender 命令行的环境中，进入本目录，运行下面任意一条命令。脚本只用 Blender 自带的 Python 和 Cycles，无需下载模型、贴图或插件。输出文件名已存在时会停止。

```bash
blender -b --factory-startup --python-exit-code 1 -P morpho.py -- --blend rebuilt.blend
blender -b --factory-startup --python-exit-code 1 -P morpho.py -- --preview wings.png --frame 93 --width 1600 --samples 20 --clay
blender -b --factory-startup --python-exit-code 1 -P morpho.py -- --preview balance.png --frame 13 --width 1920 --samples 32 --detail
```

默认使用 CPU。支持 NVIDIA OptiX 的机器可以在命令末尾加 `--gpu`。想改颜色，先看 `color()` 里的色带。想改展翅幅度，调整 `pair()` 里的旋转角度。

这是一个连续镜头。成片使用 [渲染监督器](../../skills/create-blender-story-video/scripts/render_supervisor.py) 输出 120 张 PNG，再经[帧序列校验](../../skills/create-blender-story-video/scripts/verify_frames.py)、[编码](../../skills/create-blender-story-video/scripts/encode_media.py)和[成片验证](../../skills/create-blender-story-video/scripts/verify_media.py)。视频为 1920×1080、30 fps、HEVC、无声，4K 静帧由同一场景单独渲染。
