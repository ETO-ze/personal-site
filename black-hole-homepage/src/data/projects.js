export const sideProjects = [
  {
    slug: 'authorized-digital-twin',
    label: 'AUTHORIZED DIGITAL TWIN',
    title: '先问同意，再加载真人数据。',
    copy: '默认使用合成数据。真实资料、声音和形象只有在明确授权后才会打开。',
    image: '/personal/assets/project-digital-twin.png',
    imageAlt: 'Authorized Digital Twin 本地控制台',
    art: 'twin',
    live: '/digital-twin/',
    repo: 'https://github.com/ETO-ze/authorized-digital-twin',
  },
  {
    slug: 'lumina-cd-player',
    label: 'LUMINA CD PLAYER',
    title: '把 CD 放进去，然后听。',
    copy: '为 Windows 制作的 Audio CD 播放器，带封面、歌词、转盘动画和缓冲播放。',
    art: 'disc',
    repo: 'https://github.com/ETO-ze/lumina-cd-player',
  },
  {
    slug: 'silverwing',
    label: 'GODOT 4 / GDSCRIPT',
    title: '滑翔、冲刺，再往上一层。',
    copy: '使用 Godot 4 制作的竖屏 2D 平台游戏，目前已有两关并支持存档。',
    image: '/personal/assets/project-silverwing-level.png',
    imageAlt: '银羽风环大冒险关卡画面',
    art: 'game',
    repo: 'https://github.com/ETO-ze/yinyu-fenghuan-damaoxian',
  },
  {
    slug: 'alpha-sentinel-local',
    label: 'ALPHA SENTINEL LOCAL',
    title: '市场数据，留在本地看。',
    copy: '由 FastAPI、Streamlit、SQLite 和 Docker 组成的本地行情监控工具。',
    art: 'terminal',
    repo: 'https://github.com/ETO-ze/alpha_sentinel_local',
  },
]

export const ecosystem = [
  { index: '01', name: '美股分析', copy: '市场研究工具', href: '/stock-analysis/' },
  { index: '02', name: 'Dashboard', copy: '站内服务与状态', href: '/dashboard/' },
  { index: '03', name: 'Digital Twin', copy: '授权流程演示', href: '/digital-twin/' },
  { index: '04', name: 'Food Map', copy: '个人美食地图', href: '/food-map/' },
  { index: '05', name: '项目记录', copy: '开发过程与想法', href: 'https://blog.duskrain.cn/', external: true },
  { index: '06', name: '登录', copy: '为留言功能准备', href: '/login/' },
]
