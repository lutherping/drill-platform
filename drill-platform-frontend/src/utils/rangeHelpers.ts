import { ElMessage } from 'element-plus'
import http from '@/api/http'

export interface CategoryMetaItem {
  label: string
  short: string
  enTag: string
  color: string
  bg: string
  border: string
  gradient: string
  defaultCover: string
  deliveryHint: string
}

export const CATEGORY_META: Record<string, CategoryMetaItem> = {
  vulfocus: {
    label: 'Web漏洞攻击场景',
    short: 'Web漏洞',
    enTag: 'VULFOCUS · WEB EXPLOIT',
    color: '#22d3ee',
    bg: 'rgba(6, 182, 212, 0.2)',
    border: 'rgba(34, 211, 238, 0.45)',
    gradient: 'linear-gradient(90deg, #06b6d4, #3b82f6, transparent)',
    defaultCover: '/covers/web_vuln.jpg',
    deliveryHint: '提供漏洞靶标 Web 地址 + SSH 远程处置登录'
  },
  virus_malware: {
    label: '病毒与恶意软件场景',
    short: '病毒木马',
    enTag: 'VIRUS · WORM · TROJAN',
    color: '#fb7185',
    bg: 'rgba(244, 63, 94, 0.2)',
    border: 'rgba(251, 113, 133, 0.45)',
    gradient: 'linear-gradient(90deg, #f43f5e, #fb923c, transparent)',
    defaultCover: '/covers/ransomware.jpg',
    deliveryHint: '一机多快照（勒索/挖矿/木马/蠕虫）· 提供 Windows RDP 远程桌面展示与处置'
  },
  data_breach: {
    label: '数据泄露场景',
    short: '数据泄露',
    enTag: 'DATA BREACH · EXFIL',
    color: '#38bdf8',
    bg: 'rgba(56, 189, 248, 0.2)',
    border: 'rgba(125, 211, 252, 0.45)',
    gradient: 'linear-gradient(90deg, #38bdf8, #f59e0b, transparent)',
    defaultCover: '/covers/data_breach.jpg',
    deliveryHint: '提供业务系统地址 + RDP/SSH 数据取证溯源连接'
  },
  web_deface: {
    label: '网页篡改场景',
    short: '网页篡改',
    enTag: 'WEB DEFACEMENT',
    color: '#fbbf24',
    bg: 'rgba(245, 158, 11, 0.2)',
    border: 'rgba(251, 191, 36, 0.45)',
    gradient: 'linear-gradient(90deg, #f59e0b, #ef4444, transparent)',
    defaultCover: '/covers/web_deface.jpg',
    deliveryHint: '提供要展示的门户页面与一键篡改切换 + SSH 登录应急处置'
  },
  phishing: {
    label: '邮件钓鱼场景',
    short: '邮件钓鱼',
    enTag: 'PHISHING · SOCIAL ENG',
    color: '#e879f9',
    bg: 'rgba(217, 70, 239, 0.2)',
    border: 'rgba(232, 121, 249, 0.45)',
    gradient: 'linear-gradient(90deg, #d946ef, #f59e0b, transparent)',
    defaultCover: '/covers/phishing.jpg',
    deliveryHint: '提供钓鱼演练系统 Web 入口 + SSH 后台管理与封堵连接'
  },
  combo_lateral: {
    label: '综合攻击场景',
    short: '综合多靶机',
    enTag: 'MULTI-TARGET · LATERAL',
    color: '#34d399',
    bg: 'rgba(16, 185, 129, 0.2)',
    border: 'rgba(52, 211, 153, 0.45)',
    gradient: 'linear-gradient(90deg, #10b981, #06b6d4, transparent)',
    defaultCover: '/covers/lateral_group.jpg',
    deliveryHint: '多靶机配合：第1台双网卡（对外+仅主机内网 vmbr10）+ 内网单网卡靶机联动'
  }
}

export const PRESET_COVERS = [
  { label: 'Web 漏洞突破', url: '/covers/web_vuln.jpg' },
  { label: 'SQL 注入与数据库', url: '/covers/sqli_db.jpg' },
  { label: 'RCE 命令与组件沙箱', url: '/covers/rce_upload.jpg' },
  { label: '勒索病毒加密', url: '/covers/ransomware.jpg' },
  { label: '挖矿木马高负载', url: '/covers/crypto_miner.jpg' },
  { label: '远控木马外联监测', url: '/covers/trojan_rat.jpg' },
  { label: '内网蠕虫扩散隔离', url: '/covers/network_worm.jpg' },
  { label: '敏感数据泄露', url: '/covers/data_breach.jpg' },
  { label: 'API 接口脱库审计', url: '/covers/api_leak.jpg' },
  { label: '门户网页篡改', url: '/covers/web_deface.jpg' },
  { label: '门户防篡改与恢复', url: '/covers/portal_guard.jpg' },
  { label: '钓鱼邮件投递', url: '/covers/phishing.jpg' },
  { label: '鱼叉邮件附件沙箱', url: '/covers/spear_phish.jpg' },
  { label: '多靶机横向移动', url: '/covers/lateral_group.jpg' },
  { label: '双网卡跳板内网隧道', url: '/covers/tunnel_pivot.jpg' },
  { label: '多阶段组合突破', url: '/covers/combo_win.jpg' },
  { label: '域控核心权限演练', url: '/covers/ad_domain.jpg' },
  { label: '容器集群与云原生', url: '/covers/container_sec.jpg' },
  { label: '应急响应日志溯源', url: '/covers/soc_forensics.jpg' },
  { label: 'WAF Web 安全防护', url: '/covers/custom_waf.jpg' }
]

export function getCategoryMeta(cat: string): CategoryMetaItem {
  return (
    CATEGORY_META[cat] || {
      label: cat || '演练场景',
      short: '场景',
      enTag: 'CYBER DRILL',
      color: '#22d3ee',
      bg: 'rgba(6, 182, 212, 0.18)',
      border: 'rgba(34, 211, 238, 0.42)',
      gradient: 'linear-gradient(90deg, #06b6d4, transparent)',
      defaultCover: '/covers/web_vuln.jpg',
      deliveryHint: '提供靶机访问与远程处置连接地址'
    }
  )
}

export function resolveScenarioCover(scn: any): string {
  if (scn?.cover_url) return scn.cover_url
  return getCategoryMeta(scn?.category || 'vulfocus').defaultCover
}

export const ENGINE_LABELS: Record<string, string> = {
  docker: 'Docker 轻量容器',
  pve_qemu: 'PVE 虚拟机 (QEMU)',
  pve_lxc: 'PVE 容器 (LXC)'
}

export type AssetSlotType =
  | 'manual'
  | 'script'
  | 'plan'
  | 'toolkit'
  | 'normal_html'
  | 'tampered_html'
  | 'video_attack'
  | 'video_detect'
  | 'video_response'

export async function copyText(text: string, tip = '已复制到剪贴板'): Promise<void> {
  if (!text) return
  try {
    if (navigator.clipboard && window.isSecureContext) {
      await navigator.clipboard.writeText(text)
    } else {
      const ta = document.createElement('textarea')
      ta.value = text
      ta.style.position = 'fixed'
      ta.style.left = '-9999px'
      document.body.appendChild(ta)
      ta.focus()
      ta.select()
      document.execCommand('copy')
      document.body.removeChild(ta)
    }
    ElMessage.success(tip)
  } catch {
    ElMessage.warning('复制失败，请手动选中复制')
  }
}

export async function downloadScenarioAsset(
  scenarioId: number,
  slot: AssetSlotType,
  filename?: string
): Promise<void> {
  const resp = await http.get(`/range/scenarios/${scenarioId}/files/${slot}`, {
    responseType: 'blob'
  })
  const blobUrl = window.URL.createObjectURL(new Blob([resp.data]))
  const link = document.createElement('a')
  link.href = blobUrl
  link.download = filename || `${slot}_${scenarioId}`
  document.body.appendChild(link)
  link.click()
  document.body.removeChild(link)
  window.URL.revokeObjectURL(blobUrl)
}

export function downloadRdpShortcut(ip: string, port = 3389, username = 'Administrator', title = 'target'): void {
  const params = new URLSearchParams({
    ip,
    port: String(port || 3389),
    username: username || 'Administrator',
    title: title || 'target'
  })
  const link = document.createElement('a')
  link.href = `/api/v1/range/rdp-shortcut?${params.toString()}`
  link.download = `${title}_${ip}.rdp`
  document.body.appendChild(link)
  link.click()
  document.body.removeChild(link)
}
