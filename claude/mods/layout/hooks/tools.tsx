import { atom, read } from 'claude-code'
import type { Color } from 'claude-code'

import { PROGRESS_TOOL } from './flow'
import { countLines } from './format'
import type { On } from './on'
import { parseTestResult } from './test-result'

// atomは使うファイルの中で定義しないとvalidateが状態を追えないため、ファイルごとに定義する
// 値の形を変えたら、同じキーを定義している全ファイルでshapeのタグを揃えて変える
const testPatterns = atom(
  { plugin: 'layout', key: 'testPatterns' } as const,
  null,
  { shape: 'test-patterns-1' },
)

type ToolStyle = { icon: string; color?: Color; isDim?: boolean }

const EDIT_TOOLS = new Set(['Edit', 'Write', 'NotebookEdit'])
const READ_TOOLS = new Set(['Read', 'Grep', 'Glob', 'LS'])
const AGENT_TOOLS = new Set(['Agent', 'Task'])

/**
 * ツール名からアイコンと色を決定する
 *
 * @param tool - ツール名
 * @returns アイコンと色
 */
const styleOf = (tool: string): ToolStyle => {
  if (EDIT_TOOLS.has(tool)) {
    return { icon: '✎', color: 'warning' }
  }
  if (tool === 'Bash') {
    return { icon: '▶', color: 'error' }
  }
  if (READ_TOOLS.has(tool)) {
    return { icon: '◦', isDim: true }
  }
  if (AGENT_TOOLS.has(tool)) {
    return { icon: '◆', color: 'magenta' }
  }

  return { icon: '•', isDim: true }
}

/**
 * 編集系のツールの結果から、増えた行数と減った行数を集計する
 *
 * @param tool - ツール名
 * @param output - ツールの結果
 * @returns 増えた行数と減った行数
 *   編集系のツールでないとき、または結果が出る前はnull
 */
export const lineDelta = (
  tool: string,
  output: unknown,
): { added: number; removed: number } | null => {
  if (
    (tool !== 'Edit' && tool !== 'Write') ||
    typeof output !== 'object' ||
    output === null
  ) {
    return null
  }

  const result = output as Record<string, unknown>
  // 新しく作ったファイルは差分が空になるため、書き込んだ内容の行数を数える
  if (result.type === 'create') {
    return { added: countLines(result.content), removed: 0 }
  }

  const patch = Array.isArray(result.structuredPatch)
    ? (result.structuredPatch as { lines?: unknown }[])
    : []
  const lines = patch.flatMap(hunk =>
    Array.isArray(hunk.lines) ? hunk.lines : [],
  )

  return {
    added: lines.filter(line => typeof line === 'string' && line.startsWith('+')).length,
    removed: lines.filter(line => typeof line === 'string' && line.startsWith('-')).length,
  }
}

/**
 * 編集系のツールの結果から、編集したファイルの名前を抽出する
 *
 * @param output - ツールの結果
 * @returns ファイル名
 *   パスが無いとき（NotebookEditなど）はundefined
 */
const fileNameOf = (output: unknown): string | undefined => {
  if (typeof output !== 'object' || output === null) {
    return undefined
  }

  const { filePath } = output as Record<string, unknown>

  return typeof filePath === 'string' ? filePath.split('/').pop() : undefined
}

/**
 * ツールの行にアイコン・色・増減の行数・テスト結果のバッジを付与し、編集の差分を枠で囲むフックを登録する
 *
 * @param on - フックを登録する関数
 */
export const registerTools = (on: On): void => {
  on('ui.render', { component: 'ToolUse' }, async ($, e, next) => {
    // 段階の報告は帯と区切り線に出るので、会話の中の行は出さない
    if (e.props.tool === PROGRESS_TOOL) {
      const { Box } = $.ui.resolve(e)

      return <Box />
    }

    const { Box, Text } = $.ui.resolve(e)
    const style = styleOf(e.props.tool)
    const delta = lineDelta(e.props.tool, e.props.output)
    const patterns = await read($, testPatterns)
    const result =
      e.props.tool === 'Bash' && !e.props.isRunning && patterns !== null
        ? parseTestResult(e.props.output, patterns)
        : null

    // 標準の行は先頭に1行の空きを持つため、アイコンと増減は1行下げて本文の行に揃える
    return (
      <Box flexDirection="column">
        <Box>
          <Box marginTop={1}>
            <Text color={style.color} dimColor={style.isDim}>
              {style.icon}{' '}
            </Text>
          </Box>
          <Box flexGrow={1} flexDirection="column">
            {await next(e)}
          </Box>
          {delta !== null && (
            <Box marginTop={1}>
              <Text>
                {' '}
                <Text color="success">+{delta.added}</Text>{' '}
                <Text color="error">−{delta.removed}</Text>
              </Text>
            </Box>
          )}
        </Box>
        {result !== null && (
          <Box paddingLeft={2}>
            <Text color="success">✓ {result.passed} passed</Text>
            <Text dimColor>{'  '}</Text>
            <Text color={result.failed > 0 ? 'error' : undefined} dimColor={result.failed === 0}>
              ✗ {result.failed} failed
            </Text>
          </Box>
        )}
      </Box>
    )
  })

  on('ui.render', { component: 'ToolGroup' }, async ($, e, next) => {
    const { Box, Text } = $.ui.resolve(e)

    return (
      <Box>
        <Box marginTop={1}>
          <Text dimColor>◦ </Text>
        </Box>
        <Box flexGrow={1} flexDirection="column">
          {await next(e)}
        </Box>
      </Box>
    )
  })

  on('ui.render', { component: 'ToolResult' }, async ($, e, next) => {
    if (!EDIT_TOOLS.has(e.props.tool) || e.props.isErrored) {
      return next(e)
    }

    const { Box, Text } = $.ui.resolve(e)
    const file = fileNameOf(e.props.output)

    return (
      <Box
        flexDirection="column"
        borderStyle="round"
        borderDimColor
        paddingX={1}
      >
        {file !== undefined && <Text color="cyan">{file}</Text>}
        {await next(e)}
      </Box>
    )
  })
}
