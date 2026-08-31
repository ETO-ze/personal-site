<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import CosmosScene from './components/CosmosScene.vue'
import { ecosystem, sideProjects } from './data/projects'

const menuOpen = ref(false)
const sessionUser = ref(null)
// Public contribution board feature flag. Keep the API and owner tools intact
// until the presentation direction is ready to return to the homepage.
const backersEnabled = false
const backers = ref([])
const guestbookEntries = ref([])
const guestbookBody = ref('')
const guestbookStatus = ref('')
const guestbookBusy = ref(false)
let csrfToken = ''
let observer
const signInHref = computed(() => {
  const next = window.location.pathname === '/' ? '/' : '/black-hole/'
  return `/login/?next=${encodeURIComponent(next)}`
})

function closeMenu() {
  menuOpen.value = false
}

function avatarInitial(name) {
  return Array.from((name || 'D').trim())[0]?.toUpperCase() || 'D'
}

function formatGuestbookDate(timestamp) {
  return new Intl.DateTimeFormat('zh-CN', {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  }).format(new Date(timestamp * 1000))
}

function formatBackerAmount(value) {
  const number = Number(value)
  if (!Number.isFinite(number)) return value
  return new Intl.NumberFormat('en-US', { maximumFractionDigits: 2 }).format(number)
}

async function api(path, options = {}, retry = true) {
  const method = options.method || 'GET'
  const headers = { Accept: 'application/json', ...(options.headers || {}) }
  if (method !== 'GET' && method !== 'HEAD') {
    if (!csrfToken) {
      const csrfResponse = await fetch('/api/auth/csrf', {
        credentials: 'same-origin',
        cache: 'no-store',
        headers: { Accept: 'application/json' },
      })
      if (!csrfResponse.ok) throw new Error('无法建立安全会话。')
      csrfToken = (await csrfResponse.json()).csrf_token || ''
    }
    headers['Content-Type'] = 'application/json'
    headers['X-CSRF-Token'] = csrfToken
  }
  const response = await fetch(`/api/auth${path}`, {
    ...options,
    method,
    headers,
    credentials: 'same-origin',
    cache: 'no-store',
  })
  let data = {}
  try {
    data = await response.json()
  } catch {
    data = {}
  }
  if (!response.ok) {
    if (response.status === 403 && data.error === 'csrf_rejected' && retry) {
      csrfToken = ''
      return api(path, options, false)
    }
    const error = new Error(data.message || '请求没有完成，请稍后再试。')
    error.status = response.status
    throw error
  }
  return data
}

async function loadAccountAndGuestbook() {
  try {
    const [session, guestbook, backerData] = await Promise.all([
      api('/session'),
      api('/guestbook'),
      backersEnabled ? api('/backers') : Promise.resolve({ backers: [] }),
    ])
    sessionUser.value = session.authenticated ? session.user : null
    guestbookEntries.value = guestbook.entries || []
    backers.value = backerData.backers || []
  } catch {
    guestbookStatus.value = '留言暂时无法加载。'
  }
}

function refreshAccount() {
  void loadAccountAndGuestbook()
}

async function submitGuestbook() {
  if (!sessionUser.value) {
    window.location.assign('/login/?next=/black-hole/%23guestbook')
    return
  }
  const body = guestbookBody.value.trim()
  if (!body || body.length > 500) return
  guestbookBusy.value = true
  guestbookStatus.value = '正在发布……'
  try {
    await api('/guestbook', {
      method: 'POST',
      body: JSON.stringify({ body }),
    })
    guestbookBody.value = ''
    guestbookEntries.value = (await api('/guestbook')).entries || []
    guestbookStatus.value = '留言已发布。'
  } catch (error) {
    if (error.status === 401) {
      window.location.assign('/login/?next=/black-hole/%23guestbook')
      return
    }
    guestbookStatus.value = error.message
  } finally {
    guestbookBusy.value = false
  }
}

async function deleteGuestbook(entry) {
  guestbookStatus.value = ''
  try {
    await api(`/guestbook/${encodeURIComponent(entry.id)}`, { method: 'DELETE' })
    guestbookEntries.value = guestbookEntries.value.filter((item) => item.id !== entry.id)
    guestbookStatus.value = '留言已删除。'
  } catch (error) {
    guestbookStatus.value = error.message
  }
}

onMounted(() => {
  observer = new IntersectionObserver(
    (entries) => {
      entries.forEach((entry) => {
        if (!entry.isIntersecting) return
        entry.target.classList.add('is-visible')
        observer.unobserve(entry.target)
      })
    },
    { threshold: 0.12 },
  )
  document.querySelectorAll('.reveal').forEach((element, index) => {
    element.style.transitionDelay = `${Math.min(index * 42, 260)}ms`
    observer.observe(element)
  })
  void loadAccountAndGuestbook()
  window.addEventListener('pageshow', refreshAccount)
  window.addEventListener('focus', refreshAccount)
  document.addEventListener('visibilitychange', refreshAccount)
})

onBeforeUnmount(() => {
  observer?.disconnect()
  window.removeEventListener('pageshow', refreshAccount)
  window.removeEventListener('focus', refreshAccount)
  document.removeEventListener('visibilitychange', refreshAccount)
})
</script>

<template>
  <div class="site-shell">
    <iframe
      class="black-hole-frame"
      src="/black-hole/black-hole/index.html"
      title=""
      tabindex="-1"
      aria-hidden="true"
    ></iframe>
    <CosmosScene />
    <div class="background-shade" aria-hidden="true"></div>

    <header class="site-header">
      <div class="nav-inner">
        <a class="brand" href="#home" aria-label="DuskRain 首页" @click="closeMenu">
          <img :src="'/black-hole/assets/logo.webp'" alt="" />
          <span>DuskRain</span>
        </a>

        <button
          class="menu-toggle"
          type="button"
          :aria-expanded="menuOpen"
          aria-controls="site-navigation"
          aria-label="Toggle navigation"
          @click="menuOpen = !menuOpen"
        >
          <span></span><span></span>
        </button>

        <nav id="site-navigation" class="site-nav" :class="{ 'is-open': menuOpen }" aria-label="主导航">
          <a href="#latest" @click="closeMenu">Latest</a>
          <a href="#projects" @click="closeMenu">Projects</a>
          <a href="#around" @click="closeMenu">Elsewhere</a>
          <a href="#about" @click="closeMenu">About</a>
          <a v-if="backersEnabled" href="#backers" @click="closeMenu">Backers</a>
          <a href="#guestbook" @click="closeMenu">Guestbook</a>
          <a v-if="!sessionUser" :href="signInHref">Sign in</a>
          <a
            v-else
            class="nav-account"
            href="/account/"
            :title="`${sessionUser.display_name} · 个人主页`"
            @click="closeMenu"
          >
            <span class="nav-account-avatar">
              <span>{{ avatarInitial(sessionUser.display_name) }}</span>
              <img
                v-if="sessionUser.avatar_url"
                :src="sessionUser.avatar_url"
                alt=""
                referrerpolicy="no-referrer"
              />
            </span>
            <span class="nav-account-name">{{ sessionUser.display_name }}</span>
          </a>
        </nav>
      </div>
    </header>

    <main>
      <section id="home" class="hero page-width">
        <div class="hero-copy reveal">
          <p class="kicker">DUSKRAIN / ETO-ze</p>
          <h1 class="hero-title">
            <span>SYSTEMS BUILT</span>
            <span>TO EVOLVE.</span>
          </h1>
          <p class="hero-intro">Independent software, hardware and experiments by ETO-ze.</p>
          <div class="link-row link-row--hero">
            <a href="#latest">Explore the work <span>›</span></a>
            <a href="https://github.com/ETO-ze" target="_blank" rel="noreferrer">GitHub <span>↗</span></a>
          </div>
        </div>

        <div class="now-note reveal">
          <span>NOW</span>
          <p>HoloCubic Hub · Codex OLED</p>
        </div>
      </section>

      <div id="latest" class="spotlight-stack page-width">
        <section class="spotlight spotlight--hub reveal">
          <div class="spotlight-copy">
            <p class="kicker">LATEST / HOLOCUBIC HUB</p>
            <h2>桌上的小方块，<br />有了自己的控制台。</h2>
            <p>
              Wi-Fi、天气、图片、股票、投屏和 Codex 状态，都集中在一个 Windows 工作台里。
            </p>
            <div class="link-row">
              <a href="https://github.com/ETO-ze/holocubic-hub" target="_blank" rel="noreferrer">
                查看项目 <span>↗</span>
              </a>
            </div>
          </div>
          <div class="hub-window media-window">
            <div class="window-bar"><i></i><i></i><i></i><span>HoloCubic Workbench</span></div>
            <img
              :src="'/black-hole/project-media/holocubic-hub.png'"
              alt="HoloCubic Hub Windows 工作台"
              loading="lazy"
            />
          </div>
        </section>

        <section class="spotlight spotlight--oled reveal">
          <div class="spotlight-copy spotlight-copy--center">
            <p class="kicker">CODEX OLED / RP2040</p>
            <h2>不用切窗口，<br />也知道做到哪了。</h2>
            <p>
              1.3 英寸 OLED 通过 USB 显示 Idle、Thinking、Tool 和 Done。它只接收状态，不读取对话。
            </p>
            <div class="link-row">
              <a
                href="https://github.com/ETO-ze/codex-oled-status-display"
                target="_blank"
                rel="noreferrer"
              >
                查看硬件与代码 <span>↗</span>
              </a>
            </div>
          </div>
          <div class="oled-device" aria-label="Codex OLED 状态画面">
            <span class="oled-port"></span>
            <img
              :src="'/black-hole/project-media/codex-oled.png'"
              alt="OLED 上显示 Codex Done 状态"
              loading="lazy"
            />
          </div>
        </section>

        <section class="spotlight spotlight--food reveal">
          <div class="spotlight-copy">
            <p class="kicker">DUSKRAIN FOOD MAP</p>
            <h2>吃过的店，<br />自己记。</h2>
            <p>国内使用高德，海外使用 Google Maps。评分、照片和备注都留在自己的数据库里。</p>
            <div class="link-row">
              <a href="/food-map/">打开地图 <span>›</span></a>
              <a href="https://github.com/ETO-ze/duskrain-food-map" target="_blank" rel="noreferrer">
                源代码 <span>↗</span>
              </a>
            </div>
          </div>
          <div class="food-window">
            <img
              :src="'/black-hole/project-media/food-map-live.png'"
              alt="DuskRain 吕其林美食指南实际页面"
              loading="lazy"
            />
          </div>
        </section>
      </div>

      <section id="projects" class="more-projects page-width">
        <header class="simple-heading reveal">
          <p class="kicker">MORE PROJECTS</p>
          <h2>还做了这些。</h2>
        </header>

        <div class="project-grid">
          <article
            v-for="project in sideProjects"
            :key="project.slug"
            class="project-tile reveal"
            :class="`project-tile--${project.art}`"
          >
            <div class="tile-copy">
              <p class="kicker">{{ project.label }}</p>
              <h3>{{ project.title }}</h3>
              <p>{{ project.copy }}</p>
              <div class="link-row">
                <a v-if="project.live" :href="project.live">打开 <span>›</span></a>
                <a :href="project.repo" target="_blank" rel="noreferrer">GitHub <span>↗</span></a>
              </div>
            </div>

            <img
              v-if="project.image"
              class="tile-image"
              :src="project.image"
              :alt="project.imageAlt"
              loading="lazy"
            />
            <div v-else-if="project.art === 'disc'" class="disc-art" aria-hidden="true">
              <span class="disc-ring"></span>
              <span class="disc-center"></span>
              <small>LUMINA<br />AUDIO CD</small>
            </div>
            <div v-else class="terminal-art" aria-hidden="true">
              <span>alpha_sentinel</span>
              <code>LOCAL / READY</code>
              <i></i><i></i><i></i>
            </div>
          </article>
        </div>
      </section>

      <section id="around" class="around-section page-width">
        <header class="simple-heading reveal">
          <p class="kicker">DUSKRAIN.CN</p>
          <h2>DuskRain 的其他入口。</h2>
        </header>

        <div class="service-list">
          <a
            v-for="item in ecosystem"
            :key="item.name"
            class="service-row reveal"
            :href="item.href"
            :target="item.external ? '_blank' : undefined"
            :rel="item.external ? 'noreferrer' : undefined"
          >
            <span>{{ item.index }}</span>
            <h3>{{ item.name }}</h3>
            <p>{{ item.copy }}</p>
            <i>↗</i>
          </a>
        </div>
      </section>

      <section id="about" class="about-section page-width reveal">
        <p class="kicker">ABOUT</p>
        <h2>我是 ETO-ze。</h2>
        <p class="about-copy">
          我会做网页、桌面工具、硬件和游戏。大多数项目都从一个很简单的原因开始：我自己需要它。
        </p>
        <div class="link-row link-row--large">
          <a href="https://github.com/ETO-ze" target="_blank" rel="noreferrer">GitHub <span>↗</span></a>
          <a href="https://blog.duskrain.cn/" target="_blank" rel="noreferrer">项目记录 <span>↗</span></a>
          <a href="/login/">登录留言 <span>›</span></a>
        </div>
      </section>

      <section v-if="backersEnabled" id="backers" class="backers-section page-width reveal">
        <header class="backers-heading">
          <div>
            <p class="kicker">BACKERS / THANK YOU</p>
            <h2>支持，让作品继续生长。</h2>
          </div>
          <p>感谢这些真实的支持。每一笔赞助都会被认真记录。</p>
        </header>

        <div class="backer-grid">
          <article v-for="(backer, index) in backers" :key="backer.id" class="backer-card">
            <span class="backer-index">{{ String(index + 1).padStart(2, '0') }}</span>
            <div class="backer-identity">
              <a
                v-if="backer.website_url"
                :href="backer.website_url"
                target="_blank"
                rel="noopener noreferrer"
              >{{ backer.display_name }} <span>↗</span></a>
              <h3 v-else>{{ backer.display_name }}</h3>
              <p v-if="backer.note">{{ backer.note }}</p>
            </div>
            <p class="backer-amount">
              <strong>{{ formatBackerAmount(backer.amount) }}</strong>
              <span>{{ backer.currency }}</span>
            </p>
          </article>
        </div>

        <p class="backers-note">名单按站点记录顺序展示，金额为累计公开支持。</p>
      </section>

      <section id="guestbook" class="guestbook-section page-width reveal">
        <header class="simple-heading guestbook-heading">
          <p class="kicker">GUESTBOOK / TEST</p>
          <h2>留一句话。</h2>
          <p>公开可读，登录后可以留言。</p>
        </header>

        <div class="guestbook-shell">
          <form v-if="sessionUser" class="guestbook-form" @submit.prevent="submitGuestbook">
            <label for="black-hole-guestbook">留言内容</label>
            <textarea
              id="black-hole-guestbook"
              v-model="guestbookBody"
              maxlength="500"
              rows="4"
              placeholder="写点什么……"
              required
            ></textarea>
            <div class="guestbook-form-footer">
              <span>{{ guestbookBody.length }} / 500</span>
              <button type="submit" :disabled="guestbookBusy">
                {{ guestbookBusy ? '发布中…' : '发布留言' }}
              </button>
            </div>
          </form>
          <div v-else class="guestbook-signin">
            <p>登录后才能发布留言。</p>
            <a href="/login/?next=/black-hole/%23guestbook">登录 <span>›</span></a>
          </div>

          <p class="guestbook-status" role="status" aria-live="polite">{{ guestbookStatus }}</p>

          <div class="guestbook-list" aria-live="polite">
            <p v-if="!guestbookEntries.length" class="guestbook-empty">还没有留言。</p>
            <article v-for="entry in guestbookEntries" :key="entry.id" class="guestbook-entry">
              <header>
                <span class="guestbook-avatar">
                  <span>{{ avatarInitial(entry.author.display_name) }}</span>
                  <img
                    v-if="entry.author.avatar_url"
                    :src="entry.author.avatar_url"
                    alt=""
                    referrerpolicy="no-referrer"
                  />
                </span>
                <span class="guestbook-author">
                  <strong>{{ entry.author.display_name }}</strong>
                  <time :datetime="new Date(entry.created_at * 1000).toISOString()">
                    {{ formatGuestbookDate(entry.created_at) }}
                  </time>
                </span>
                <button
                  v-if="entry.can_delete"
                  class="guestbook-delete"
                  type="button"
                  @click="deleteGuestbook(entry)"
                >
                  删除
                </button>
              </header>
              <p>{{ entry.body }}</p>
            </article>
          </div>
        </div>
      </section>
    </main>

    <footer class="site-footer page-width">
      <div class="footer-shell">
        <div class="footer-intro">
          <a class="brand brand-footer" href="#home">
            <img :src="'/black-hole/assets/logo.webp'" alt="" />
            <span>DuskRain</span>
          </a>
          <p>一个持续整理作品、实验和长期项目的个人站点。</p>
        </div>

        <nav class="footer-directory" aria-label="页脚导航">
          <section>
            <h2>浏览</h2>
            <a href="#latest">近期更新</a>
            <a href="#projects">项目</a>
            <a v-if="backersEnabled" href="#backers">贡献榜</a>
            <a href="#guestbook">留言板</a>
            <a href="https://blog.duskrain.cn/" target="_blank" rel="noopener noreferrer">博客</a>
          </section>
          <section>
            <h2>账户</h2>
            <a href="/account/">个人中心</a>
            <a v-if="!sessionUser" :href="signInHref">登录或注册</a>
            <a href="/community/">账户服务说明</a>
          </section>
          <section>
            <h2>法律与数据</h2>
            <a href="/privacy/">隐私政策</a>
            <a href="/terms/">服务条款</a>
            <a href="/privacy/#cookies">Cookie 与会话</a>
          </section>
          <section>
            <h2>更多</h2>
            <a href="https://github.com/ETO-ze" target="_blank" rel="noopener noreferrer">GitHub</a>
            <a href="/black-hole/archive/">旧版主站归档</a>
            <a href="mailto:prdusk.com@gmail.com">联系</a>
          </section>
        </nav>

        <div class="footer-note">
          <p>站内账户仅用于留言和资料管理。第三方登录只读取完成身份验证所需的基础资料。</p>
        </div>

        <div class="footer-bottom">
          <p>Copyright © 2026 ETO-ze. All rights reserved.</p>
          <div>
            <a href="/privacy/">隐私</a>
            <a href="/terms/">条款</a>
            <span>China · 简体中文</span>
          </div>
        </div>
      </div>
    </footer>
  </div>
</template>
