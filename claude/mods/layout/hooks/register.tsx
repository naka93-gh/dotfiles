import type { Register } from 'claude-code'

import { registerBand } from './band'
import { clearDoneProgress, registerFlow, registerProgressTool } from './flow'
import { isChangingCall, refreshGit, registerGit } from './git'
import { registerPane } from './pane'
import { loadTestPatterns } from './test-result'
import { registerTools } from './tools'
import { registerTranscript } from './transcript'
import {
  addContextDelta,
  completeTurn,
  countToolCall,
  registerTurn,
  startTurn,
} from './turn'
import { loadUsage, measureUsage, registerUsage } from './usage'

/**
 * 会話・ツールの行・入力欄の周り・横のパネルの見た目を変更するフックを登録する
 *
 * マッチャーの無いフックは1つのイベントに1回しか登録できないため、複数の部品が使うイベントはここで登録する
 *
 * @param on - フックを登録する関数
 */
export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    await registerProgressTool($)
    await loadUsage($)
    await refreshGit($)
    await loadTestPatterns($)

    return next(e)
  })

  on('prompt.submit', async ($, e, next) => {
    await clearDoneProgress($)
    await startTurn($)

    return next(e)
  })

  on('tool.call', async ($, e, next) => {
    const ran = await next(e)
    countToolCall(e, ran)
    if (isChangingCall(e)) {
      await refreshGit($)
    }

    return ran
  })

  on('turn.complete', async ($, e, next) => {
    await completeTurn($)
    await refreshGit($)

    return next(e)
  })

  on('session.measure', async ($, e, next) => {
    await measureUsage($, e)
    await addContextDelta($, e)

    return next(e)
  })

  registerFlow(on)
  registerUsage(on)
  registerGit(on)
  registerTranscript(on)
  registerTools(on)
  registerTurn(on)
  registerBand(on)
  registerPane(on)
}
