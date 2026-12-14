import type { On } from 'claude-code'
import { describe, expect, test } from 'claude-code/testing'
import type { Engine } from 'claude-code/testing'

import { parseTestResult } from './test-result'

const PATTERNS = { passed: '(\\d+) pass\\b', failed: '(\\d+) fail\\b' }

describe('parseTestResult', () => {
  test('成功数と失敗数が出力にあるとき両方の件数を返却する', () => {
    const stdout = ' 41 pass\n 1 fail\nRan 42 tests across 2 files.'

    expect(parseTestResult({ stdout }, PATTERNS)).toEqual({
      passed: 41,
      failed: 1,
    })
  })

  test('件数がstderrにあるとき読み取った件数を返却する', () => {
    expect(parseTestResult({ stderr: ' 3 pass' }, PATTERNS)).toEqual({
      passed: 3,
      failed: 0,
    })
  })

  test('片方の件数なしのとき0を補った件数を返却する', () => {
    expect(parseTestResult({ stdout: ' 2 fail' }, PATTERNS)).toEqual({
      passed: 0,
      failed: 2,
    })
  })

  test('どちらの件数も見つからないときnullを返却する', () => {
    expect(parseTestResult({ stdout: 'ok' }, PATTERNS)).toBeNull()
  })

  test('出力が文字列またはnullのときnullを返却する', () => {
    expect(parseTestResult('1 pass', PATTERNS)).toBeNull()
    expect(parseTestResult(null, PATTERNS)).toBeNull()
  })
})

describe('loadTestPatterns', () => {
  /**
   * セッションを開始し、testPatternsに保存された値を返却する
   *
   * テストの$にはfsが無く直接呼べないため、セッションの開始で呼ばれる読み込みを経由する
   * セッションの開始ではGit・使用状況の取得とツールの登録も実行されるため、それらにも応答する
   *
   * @param $ - テストのエンジンのインターフェース
   * @param on - エンジンの代わりに応答するフックを登録する関数
   * @param readConfig - 設定ファイルの読み込みへの応答
   * @returns 保存された値
   */
  const loadWith = async (
    $: Engine,
    on: On,
    readConfig: () => { value: string },
  ): Promise<unknown> => {
    let saved: unknown
    on('session.start', (_, e) => ({ cwd: e.cwd }))
    on('fs.read', readConfig)
    on('process.run', () => ({
      value: {
        exitCode: 1,
        stdout: '',
        stderr: '',
        isStdoutTruncated: false,
        isStderrTruncated: false,
      },
    }))
    on('session.usage', () => ({
      value: { startedAt: 0, context: { window: 200_000 }, rateLimits: [] },
    }))
    on('tool.register', () => ({ value: { tool: 'flow_progress' } }))
    on('state.set', (_, e, next) => {
      if (e.key === 'testPatterns') {
        saved = (e.value as { value: unknown }).value
      }
      return next(e)
    })

    await $.session.start({
      cwd: '/',
      surface: 'terminal',
      isInteractive: true,
    })

    return saved
  }

  test('設定が正しいとき正規表現の組を保存する', async ($, on) => {
    const saved = await loadWith($, on, () => ({
      value: JSON.stringify({ testResult: PATTERNS }),
    }))

    expect(saved).toEqual(PATTERNS)
  })

  test('設定ファイルが見つからないときnullを保存する', async ($, on) => {
    const saved = await loadWith($, on, () => {
      throw new Error('not found')
    })

    expect(saved).toBeNull()
  })

  test('testResult欠落のときnullを保存する', async ($, on) => {
    const saved = await loadWith($, on, () => ({ value: '{}' }))

    expect(saved).toBeNull()
  })

  test('failed欠落のときnullを保存する', async ($, on) => {
    const saved = await loadWith($, on, () => ({
      value: JSON.stringify({ testResult: { passed: PATTERNS.passed } }),
    }))

    expect(saved).toBeNull()
  })

  test('正規表現が不正なときnullを保存する', async ($, on) => {
    const saved = await loadWith($, on, () => ({
      value: JSON.stringify({ testResult: { passed: '(', failed: '(' } }),
    }))

    expect(saved).toBeNull()
  })

  test('JSONが不正なときnullを保存する', async ($, on) => {
    const saved = await loadWith($, on, () => ({ value: '{' }))

    expect(saved).toBeNull()
  })
})
