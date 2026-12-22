# MouseKeybind-omarchy

受 https://github.com/petoncle/mousemaster 的键盘提示网格交互启发，独立实现的 Hyprland / Wayland 点击工具。不是官方 Linux 移植，也不宣称完整兼容原项目。未复制上游 Java 代码或图像资源；所附 Wayland 协议 XML 保留自己的版权和许可，见 protocols/README.md。

核心交互：**选区域 → 选落点 → 明确按键点击 → 退出后恢复输入**。标签显示在目标原位置，不放大屏幕，也不显示旁置预览。

## 功能与边界

- 默认两阶段定位：可配置粗网格 → 固定 6×6 细网格 → 直接定位；3×3 递归末级分区仅按需启用。
- 定位后用方向键微调：点按 1 个逻辑像素，长按线性加速，松开即停。
- 左键、右键、中键、双击，以及一次点击后退出。
- 同一次启动中连续定位和点击，支持切换显示器。
- 原位透明选区、描边字母、定位圆环和分阶段按键提示。
- Esc 退出、焦点丢失自动关闭、再次启动关闭已有实例，以及独立的 `--quit` 退出通道。
- 不需要 root，不读取 `/dev/input`，不安装常驻服务，不采集屏幕截图。

当前不支持拖拽、滚动、UI 元素识别、缩放、键位重映射或上游 `.properties` 配置。**落点是当前分区中心取整后的坐标，不是自动识别到的按钮中心；可继续细分或定位后用方向键修正。** 已统一落点标记与鼠标使用的整数坐标，但不能据此认定所有偏差反馈均已修复，见下文“定位精度与已知问题”。

## 快速开始

在项目根目录、Hyprland 的 Wayland 会话中执行：

```sh
make
./bin/mousekeybind-omarchy --doctor
./bin/mousekeybind-omarchy
```

`make` 编译本地 Wayland 点击后端；`--doctor` 只检查环境，不移动或点击鼠标。

已有用户级命令入口时，也可以直接使用：

    mousekeybind-omarchy
    mousekeybind-omarchy --button right
    mousekeybind-omarchy --double
    mousekeybind-omarchy --settings
    mousekeybind-omarchy --button middle

如果当前终端尚未包含 ~/.local/bin，直接执行：

    /home/th/.local/bin/mousekeybind-omarchy

本机已有的应用启动器入口可搜索 MouseKeybind；项目的 `make` 不会为其他机器自动创建桌面入口。

## 交互流程

1. 启动后输入目标区域中央的字母标签（默认两字母，不需要 Shift）。
2. 原区域直接显示 6×6 透明细网格和字母标签，不缩放、不另开预览框。
3. 输入原位字母标签后直接定位到该格中心，不点击；不必再选数字或按 Enter 确认。
4. 网格消失，进入正常操作模式，保留落点圆环和按键提示；可用方向键微调，然后点击。

### 末级分区与精确落点

这是可选操作，不增加默认流程的步骤：需要更细分区时，按住 Shift 输入细选标签的最后一个字母，才进入 3×3 末级分区。随后按数字继续细分，Enter 只确认定位，不点击。普通输入细选标签仍直接定位。

数字对应屏幕从上到下、从左到右的九宫格，不是数字小键盘的物理排列：

    1 2 3
    4 5 6
    7 8 9

- 每按一个数字，只保留对应区域，再将其细分为 3×3；主键区数字与启用数字输入的小键盘均可使用。
- 分区宽、高都不超过 1 个逻辑像素时停止继续细分，仍需 Enter 确认；不自动点击或退出。
- Backspace 返回上一级；连续返回可回到 6×6 字母细选和全屏粗选。
- Enter 可在任意末级分区确认中心；如果原细格中心已合适，不按 Shift，普通输入细选字母即可直接定位。
- 黄色中心点表示真正将用于移动和点击的整数坐标，外部十字短臂帮助找到小区域，不穿过内部网格。
- 网格始终显示在原位置，不放大。小格内不强塞难以辨认的数字，按键映射显示在避让选区的帮助中；足够大的分区才显示原位数字。
- 小目标和底层文字仍可能视觉重叠；可在定位后用方向键修正。不能把“可细分到像素级”理解为自动识别目标。

### 方向键微调与长按加速

只在定位后生效；默认细选标签完成即定位，可选末级分区则按 Enter 确认。粗选、细选和末级分区期间方向键不移动光标。

- 点按 ↑ / ↓ / ← / →：沿对应方向移动 1 个逻辑像素。
- 按住超过 200 毫秒：从 20 逻辑像素/秒开始，以 240 逻辑像素/秒²线性加速。速度随时间线性增加，不是每次重复按键倍增；加速按实际经过时间计算，不依赖系统键盘重复率。
- 松开立即停止，无惯性。重新按下或换方向时从低速重新开始；同时按多个方向时以最后按下的方向为准，不合成斜向运动。
- 移动限制在当前显示器内；需要换屏时使用 Tab。落点圆环及后续点击位置跟随微调后的坐标，不会回到原网格中心。
- 点击、F 重选、切屏、退出或失去键盘焦点会停止移动；点击后需要重新按下方向键才继续移动。

### 定位后的点击按键

正常操作模式参考了上游 IJKL 配置的主要点击按键。以下 F、Q、P 表示直接按对应字母键，无需按住 Shift；建议关闭 Caps Lock。

    ;           左键单击，点击后仍保持操作模式
    快速按两次 ; 左键双击，由系统/目标应用的双击时间阈值决定
    '           右键单击
    右 Shift    中键单击
    .           左键单击并退出
    J           左键单击
    K           中键单击
    L           右键单击
    F           重新显示标签，选择下一个位置
    Q / P / Esc 退出，恢复普通键盘输入

本版在点击按键松开时发送一次完整点击，避免 Wayland 焦点切换造成按键释放丢失。快速连续按两次同一个点击键即可触发双击；不提供按住按钮拖拽。按键不会发给正在点击的文本框，因此需要打字或恢复普通鼠标操作时先按 Esc 退出。

### 退出与恢复输入

退出保护：浮窗失去键盘焦点约 150 毫秒后会自动关闭，避免留下无法操作的顶层遮挡；点击时正常的短暂焦点交接不会退出。启动后 1 秒仍未获得键盘焦点也会关闭。

若按键无法退出，可再次运行 mousekeybind-omarchy（或再次从应用启动器启动），它会关闭已有浮窗，而不是仅提示“已经打开”。也可以明确执行：

    mousekeybind-omarchy --quit

该退出通道使用当前桌面会话内的本地 socket，不依赖浮窗键盘焦点；没有运行实例时不会启动新浮窗。--doctor 仍只检查环境，不关闭当前实例。退出通道不替代进程管理：若整个事件循环卡死，请结束该进程。

### 选择阶段与辅助按键

Enter 是保留的便捷操作：定位后按 Enter 执行命令行选定的 --button / --double 动作；F2 只切换 Enter 的单击/双击。; 始终只产生一个左键点击，不受 F2 影响。

标签选择期间，Backspace 删除输入；细选时输入为空则返回全屏网格，末级分区时逐层返回。细选和末级分区时 Enter 只定位当前区域中心；粗选时 Enter 不执行操作。Q/P/F 在字母标签阶段仍是普通标签字母，在数字分区阶段不执行操作；确认定位后才恢复退出或重选功能。
Tab / Shift+Tab：切换下一个 / 上一个屏幕。
Esc：取消，不点击。
默认 120 秒没有按键会自动取消；--timeout 30 可覆盖此时限。


### 显示方式

细选标签直接显示在原位置，采用白色粗体和深色描边，无标签底板；选区背景完全透明，仅保留轻微网格和边框。字号按实际字形宽高适配格子，避免固定压到旧版的小字号或挤出格子。输入前缀后只显示匹配标签。标签仍可能与底层文字重叠，不保证完全无遮挡。

按键提示面板优先避让标签：全屏粗选期间隐藏面板；细选期间将面板放在整个选区之外（包括边框和阴影间距），没有足够空间时隐藏。完成定位后恢复操作提示。隐藏面板不影响字母选择、Backspace、Tab 或 Esc 等按键。

程序不采集屏幕截图，不显示放大或旁置预览。F 直接重新显示网格，保持已有窗口和键盘焦点。

一次启动可以连续定位、方向键微调和点击，直到主动退出或无操作超时。不在后台常驻、不自启动，不需要 root，不读取 /dev/input，不记录全局按键。启动直接显示网格；设置页面会在当前 Hyprland 会话注册全局唤起键，默认使用 `SUPER + B` 唤起选择器。不提供拖拽或滚动。

## 命令行参数

| 参数 | 作用 |
| --- | --- |
| `--button left\|right\|middle` | 设置定位后 Enter 使用的鼠标按键，默认 `left` |
| `--double` | 设置定位后 Enter 执行双击；不会在选完标签时自动点击 |
| `--timeout SECONDS` | 覆盖无操作超时，必须是大于 0 的有限数值 |
| `--monitor NAME` | 指定显示器输出名称，默认选择当前屏幕 |
| `--doctor` | 检查 Hyprland IPC、GTK4 layer-shell 和 virtual-pointer，不关闭已有实例 |
| `--quit` | 关闭已有实例；没有实例时直接返回，不打开浮窗 |
| `--settings` | 打开全局唤起键设置页面 |
| `--version` | 显示版本 |
| `-h` / `--help` | 显示帮助 |

例如：

```sh
./bin/mousekeybind-omarchy --timeout 30
./bin/mousekeybind-omarchy --button right
./bin/mousekeybind-omarchy --double
./bin/mousekeybind-omarchy --settings
hyprctl monitors -j
```

从最后一个命令的输出中取得显示器 `name` 后，可传给 `--monitor`。选择器已运行时，再执行普通启动命令会关闭它，而不是修改运行中的参数。

## 定位精度与已知问题

### 区域选中了，落点仍有一点偏差

此前收到“完成区域选择后仍有轻微偏差”的反馈。本次确认并处理了两项问题：原流程止于 6×6 细格中心，缺少进一步细分；落点标记保留小数坐标，而移动光标时才取整。现在增加递归末级分区，并让预览标记、定位、微调和点击共用屏幕内的整数坐标。

在当前单屏、缩放 1 的专用绘图区和文本窗口中，已验证中心、左上、右下三个内部目标点：预设目标、真实光标与接收端点击坐标一致。**这不代表已经确认原反馈的全部原因，也不代表其他缩放、多屏和应用场景均无偏差。**

现有实现有以下精度边界：

1. 默认 6×6 字母细选后直接定位。按住 Shift 输入最后一个细选字母，可进入数字递归分区；确认的仍是当前分区中心，不是自动识别到的目标。
2. 默认粗网格为 24×14。在 3440×1440、缩放 1 的屏幕上，每个细格约为 **23.9×17.1 逻辑像素**，所以任意目标位置可能与最近格子中心有距离。
3. 末级黄色点、落点圆环、鼠标移动及点击使用同一个整数坐标，并限制在当前屏幕内。文字标签的可见笔画中心不应当被当作精确像素标记。
4. 末级分区可细化至宽高不超过 1 个逻辑像素；确认后仍可用方向键逐逻辑像素微调，长按线性加速。

网格离散化是已知实现限制，但不能据此认定反馈中的偏差全部由它造成，也不能排除缩放、坐标换算或具体应用的问题。

可先用末级数字分区细化或定位后用方向键修正，也可按 F 重选；无需为了精度盲目增加粗网格密度。排查剩余偏差时建议记录目标应用、字母及数字选择路径、预期与实际位置，以及以下只读信息：

```sh
hyprctl monitors -j
hyprctl cursorpos -j
./bin/mousekeybind-omarchy --doctor
```

### 其他限制

- 自动识别按钮、链接、输入框等控件尚未实现。
- 目前仅有单显示器、缩放 1 的实际硬件验证；多屏、旋转和缩放的坐标逻辑有自动测试，不等于完整硬件实测。
- 启动期间拔插显示器不受支持，请关闭后重新启动。
- 锁屏及安全授权窗口不是支持目标。

## 配置

配置文件可选；不存在时使用默认值。示例见 [config.example.toml](config.example.toml)。在项目根目录执行以下命令可创建配置；`cp -i` 会在已有文件时询问是否覆盖：

```sh
mkdir -p ~/.config/mousekeybind-omarchy
cp -i config.example.toml ~/.config/mousekeybind-omarchy/config.toml
```

每次启动重新读取；运行中的选择器不会热重载。默认配置：

    columns = 24
    rows = 14
    alphabet = "asdfghjklqwertyuiopzxcvbnm"
    font_size = 14.0
    idle_timeout = 120.0
    activation_key = "SUPER + B"

alphabet 必须由不重复的小写英文字母组成，至少两个字符；末级分区固定使用数字 1–9，不受此项影响。idle_timeout = 0 禁用自动取消。font_size 控制标签字号，细选字号上限为 14，并按格子大小限制以避免重叠。行列过大可能导致标签太密，建议保留默认值；很小的目标可使用末级递归分区。选择点仍是当前区域中心，不是对按钮或链接进行语义识别。

| 配置项 | 允许值 |
| --- | --- |
| `columns` / `rows` | 1–256 的整数，仅设置粗网格；字母细网格固定为 6×6，末级分区固定为 3×3 |
| `alphabet` | 至少两个互不重复的小写 ASCII 字母 |
| `font_size` | 4–128 的有限数值；显示时仍受格子大小限制 |
| `idle_timeout` | 0–86400 秒；0 禁用自动取消 |
| `activation_key` | Hyprland 组合键，默认 `SUPER + B` |

配置必须是扁平 TOML；未知字段及无效值会报错。命令行 `--timeout` 优先于配置，但不接受 0；要禁用超时，请使用配置文件。

## 支持范围

实测环境：Omarchy，Hyprland 0.56.2，Wayland，GTK 4.24.1，gtk4-layer-shell 1.3.0，Python 3.14.8；3440×1440、缩放 1 的单显示器。

该版本使用 Hyprland 0.56 Lua dispatcher：hl.dsp.cursor.move。不是 X11 应用；不支持 GNOME/KDE，也不保证旧版 Hyprland 的传统 dispatch 命令兼容。
多屏切换、负坐标、旋转及缩放的坐标处理已有代码/单元测试，但当前没有多屏或缩放硬件实测。启动期间拔插显示器不受支持，需关闭后重新启动。
锁屏和安全授权窗口不属于支持目标。

## 依赖与构建

需要 Hyprland、Wayland 桌面会话、Python 3.11 或以上（使用标准库 `tomllib`），以及 GTK4、gtk4-layer-shell、PyGObject、pycairo、C 编译器、make、pkg-config、Wayland 开发库和 wayland-scanner。

兼容 Arch 系统上的相关包名：

    gcc make pkgconf wayland gtk4 gtk4-layer-shell python python-gobject python-cairo

测试真实桌面需要 wtype；可选的测试截图使用 grim。程序本身不依赖 grim，也不依赖 wtype 执行点击。

    # 在项目根目录执行
    make
    ./bin/mousekeybind-omarchy --doctor

启动器固定使用 `/usr/bin/python`，确保能加载系统安装的 GI 绑定；仅在虚拟环境中安装 Python 包不能替代 GTK/Wayland 系统依赖。程序会在 GTK 加载前预加载 gtk4-layer-shell。

## 测试

普通自动测试，不向真实桌面注入点击：

    make test

普通测试默认跳过两项需要真实桌面的超时测试。原生后端测试会使用本地模拟 Wayland 服务，运行实际编译出的 C 库。

真实桌面测试（会暂时显示覆盖层）：

    make desktop-test

desktop-test 创建专用绘图区及文本输入窗口，仅点击测试窗口内部。测试期间请勿操作键鼠。除点击和键位检查外，测试还创建独立 layer-shell 浮窗抢占键盘焦点，验证旧选择层自动关闭，并验证外部退出、再次启动关闭以及退出后输入框可输入文字。最后恢复鼠标位置和原窗口焦点。单元测试中的 pointer 测试使用真实编译出的 C 后端和本地模拟 Wayland 服务；不是替代桌面实测的“成功”占位输出。

测试集覆盖定位不点击、方向键单步微调、长按线性加速、松键停止、屏幕边界、微调后点击、点击保持模式、两次 ; 被接收端识别为双击（第二次 pressed count=2）、右键、中键、F 重选不同位置、. 点击退出、Q/P/Esc 退出、命令行默认动作、F2 切换和异常焦点退出保护。长按场景在专用窗口中采样真实光标位置，检查加速、松键停止及按键不泄漏。文本框场景使用数字验证输入恢复，避免中文输入法预编辑影响结果；它不覆盖所有应用或输入法弹窗。

仅验证原生点击后端时，可执行：

```sh
make -C native
/usr/bin/python -m unittest discover -s tests -p test_pointer.py -v
```

末级分区另有递归、逐层回退、最小尺寸、数字及数字小键盘输入、Enter 只定位和整数落点一致性测试。桌面测试在绘图区及文本输入窗口分别检查中心、左上、右下的预设整数目标，直接比较真实光标及接收端点击坐标，不只检查“收到一次点击”。

测试通过表示所覆盖场景通过，并不代表所有应用、输入法、显示器布局或定位偏差都已验证。

## 常见问题

| 现象 | 检查与处理 |
| --- | --- |
| 缺少 `libmousekeybind-pointer.so` | 在项目根目录执行 `make` |
| 缺少 `gi`、GTK 或 layer-shell | 检查系统依赖，使用 `./bin/mousekeybind-omarchy` 启动，不要换成缺少 GI 的虚拟环境 Python |
| 提示需要 Hyprland / Wayland | 从目标 Hyprland 会话内运行，并检查 `WAYLAND_DISPLAY`、`HYPRLAND_INSTANCE_SIGNATURE` |
| virtual-pointer 或 layer-shell 不受支持 | 先执行 `--doctor`；本项目不能在任意 Wayland 合成器上运行 |
| 点中输入框后不能打字 | 选择器仍在接收键盘；按 Esc 退出，或定位后直接按 `.` 点击并退出 |
| 浮窗无法用按键退出 | 再次启动程序，或从另一个可用终端执行 `mousekeybind-omarchy --quit`；事件循环完全卡死时需结束对应进程 |
| 第二次启动没有打开网格 | 属于单实例切换行为：第二次启动关闭已有实例，再运行一次才重新打开 |

## 实现与项目结构

`Selection` 计算网格中心，`Desktop` 通过 Hyprland IPC 移动光标，`Pointer` 通过 C 后端发送 Wayland 鼠标按钮事件。GTK4 layer-shell 提供输入提示与键盘接收层；原生后端本身不负责移动光标。

    mousemaster_linux/app.py        GTK4 全屏透明选择层
    mousemaster_linux/overlay.py    原位网格、标签和分阶段按键提示
    mousemaster_linux/selection.py  粗选 → 细选 → 递归末级分区与逐层返回
    mousemaster_linux/model.py      坐标、网格、标签与输入过滤
    mousemaster_linux/config.py     TOML 读取与校验
    mousemaster_linux/desktop.py    Hyprland 屏幕信息和光标定位
    mousemaster_linux/pointer.py    C 后端的 ctypes 封装
    mousemaster_linux/surface.py    立即提交 Wayland 焦点状态的 GTK 绑定
    mousemaster_linux/control.py    不依赖键盘焦点的本地退出通道
    native/                        Wayland 虚拟鼠标按钮后端
    protocols/                     协议 XML 与来源说明
    tests/                         自动测试和隔离桌面测试
    bin/mousekeybind-omarchy          启动入口

## 用户级安装与卸载

构建成功后，可在项目根目录创建用户级命令入口：

```sh
mkdir -p ~/.local/bin
ln -s "$(pwd)/bin/mousekeybind-omarchy" "$HOME/.local/bin/mousekeybind-omarchy"
```

命令不强制覆盖已有文件；若入口已存在，请先确认其指向。确保 `~/.local/bin` 在 PATH 中，或者直接使用完整路径。此方式保留源码目录，不是独立打包安装；当前没有 `make install` 目标。

~/.local/bin/mousekeybind-omarchy 是指向本目录 bin/mousekeybind-omarchy 的符号链接。不要直接移动源码目录；移动后需要更新链接。
桌面入口位于 ~/.local/share/applications/mousekeybind-omarchy.desktop，里面使用本机绝对路径。

卸载入口（不会删除源码）：

    rm ~/.local/bin/mousekeybind-omarchy
    rm ~/.local/share/applications/mousekeybind-omarchy.desktop
    update-desktop-database ~/.local/share/applications

没有安装后台服务、开机自启或全局快捷键。若希望绑定启动快捷键，可在确认空闲组合后再添加，避免覆盖现有配置。

## Arch Linux 打包

仓库根目录的 `PKGBUILD` 可用于生成 Arch 安装包。它会编译 Wayland 原生后端，并把启动器、桌面入口、示例配置和许可证安装到系统路径：

```sh
makepkg --syncdeps --cleanbuild
sudo pacman -U mousekeybind-omarchy-*.pkg.tar.zst
```

推送 `v*` 标签或手动运行 GitHub Actions 的 `Build Arch package` 工作流，会在 Arch 构建环境中生成 `x86_64` 安装包。构建产物会上传为 Actions artifact；版本标签还会附加到对应的 GitHub Release，便于后续提交到 AUR。

## 来源与许可说明

- 交互参考：[petoncle/mousemaster](https://github.com/petoncle/mousemaster)。本项目是独立的点击功能实现，不应据此推断与上游功能或配置兼容。
- Wayland 协议来自 swaywm/wlr-protocols，来源及版权说明见 [protocols/README.md](protocols/README.md)；原许可保留在 XML 及生成文件中。
- 第三方协议许可不等同于整个项目的许可声明；当前目录未提供项目级 `LICENSE`，对外发布前应明确项目整体许可。
