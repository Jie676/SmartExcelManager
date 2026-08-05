# Flask Launcher Release Template

这个目录提供一个可复用的 Windows Launcher 模板，用于 Release 模式下启动 Flask 服务、自动打开浏览器、展示状态和日志。

## 运行方式

```powershell
python launcher\launcher.py
```

## 默认行为

- 启动后会读取或创建 `launcher\launcher_settings.json`
- 默认使用 `app.py` 作为 Flask 入口命令占位
- 启动成功后自动打开浏览器
- 关闭窗口时会停止 Flask 进程并退出

## 接入其他项目

把整个 `launcher/` 文件夹复制到其他 Flask 项目中，然后修改 `launcher\launcher_settings.json` 里的 `launch_command`，例如：

```json
{
  "launch_command": ["python", "app.py"]
}
```

如果你的 Flask 入口不是 `app.py`，把命令改成实际脚本即可。
