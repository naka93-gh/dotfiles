export type Flow = 'task' | 'agent-flow'

export type ReviewCounts = { high: number; mid: number; low: number }

export type FlowProgress = {
  flow: Flow
  stage: string
  detail?: string
  review?: ReviewCounts
  startedAt: number
}

export type RateLimit = { kind: string; percentUsed: number; resetsAt?: string }

export type Usage = { contextPercent?: number; rateLimits: RateLimit[] }

export type Clock = { busySince: number | null; now: number }

export type TurnStat = {
  durationMs: number
  tools: number
  commits: number
  contextDelta: number | null
}

export type FileChange = { path: string; added: number; removed: number }

export type GitInfo = { branch: string; uncommitted: number; changes: FileChange[] }

export type TestPatterns = { passed: string; failed: string }

declare module 'claude-code' {
  interface PluginState {
    layout: {
      progress: Shaped<FlowProgress | null>
      usage: Shaped<Usage | null>
      clock: Shaped<Clock>
      separators: Shaped<Record<string, string>>
      turns: Shaped<TurnStat[]>
      git: Shaped<GitInfo | null>
      testPatterns: Shaped<TestPatterns | null>
    }
  }
}
