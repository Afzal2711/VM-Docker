import {
  LayoutDashboard, FileText, ListChecks, Check, History, Search, Bell, Plus,
  ArrowRight, ShieldCheck, Clock3, ChevronRight, Upload, Database, Users,
  Settings, LogOut, Sparkles, X, Send, BookOpen, SlidersHorizontal,
  TriangleAlert, Link2, MoreHorizontal, Download, LockKeyhole, Eye, Pencil,
  Trash2, Activity, RefreshCw, UserPlus, Save, KeyRound, Network, FileCheck2,
  CircleCheck, Ban, RotateCw, ExternalLink, ChevronDown, ShieldAlert, Mail,
  PanelLeftClose, PanelLeftOpen, EyeOff, TrendingUp, User, ArrowLeft, Landmark, Scale,
  Gauge, Cpu, Globe, FileSearch, ScanSearch, BadgeCheck
} from 'lucide-react'

const iconMap = {
  grid: LayoutDashboard, file: FileText, review: ListChecks, check: Check, history: History,
  search: Search, bell: Bell, plus: Plus, arrow: ArrowRight, shield: ShieldCheck,
  clock: Clock3, chevron: ChevronRight, upload: Upload, database: Database, users: Users,
  settings: Settings, logout: LogOut, sparkle: Sparkles, close: X, send: Send, book: BookOpen,
  filter: SlidersHorizontal, alert: TriangleAlert, link: Link2, more: MoreHorizontal,
  download: Download, lock: LockKeyhole, eye: Eye, edit: Pencil, trash: Trash2,
  activity: Activity, refresh: RefreshCw, userPlus: UserPlus, save: Save, key: KeyRound,
  network: Network, fileCheck: FileCheck2, circleCheck: CircleCheck, ban: Ban, rotate: RotateCw,
  external: ExternalLink, down: ChevronDown, shieldAlert: ShieldAlert, mail: Mail,
  panelClose: PanelLeftClose, panelOpen: PanelLeftOpen, eyeOff: EyeOff,
  trending: TrendingUp, user: User, arrowLeft: ArrowLeft, landmark: Landmark, scale: Scale,
  gauge: Gauge, cpu: Cpu, globe: Globe, fileSearch: FileSearch, scan: ScanSearch, badgeCheck: BadgeCheck,
}

export default function Icon({ name, size = 18 }) {
  const LucideIcon = iconMap[name]
  return <LucideIcon size={size} strokeWidth={1.8} aria-hidden />
}
