import { atom, read } from 'claude-code'

import { DONE, STAGES } from './flow'
import {
  colorOf,
  filledCells,
  formatElapsed,
  formatReset,
  labelOf,
} from './format'
import type { On } from './on'
import { TICK_MS } from './usage'

// atomは使うファイルの中で定義しないとvalidateが状態を追えないため、ファイルごとに定義する
// 値の形を変えたら、同じキーを定義している全ファイルでshapeのタグを揃えて変える
const clock = atom(
  { plugin: 'layout', key: 'clock' } as const,
  { busySince: null, now: 0 },
  { shape: 'clock-1' },
)
const progress = atom({ plugin: 'layout', key: 'progress' } as const, null, {
  shape: 'progress-3',
})
const usage = atom({ plugin: 'layout', key: 'usage' } as const, null, {
  shape: 'usage-1',
})

const SPINNER = ['⠋', '⠙', '⠹', '⠸', '⠼', '⠴', '⠦', '⠧', '⠇', '⠏']
const BAR_WIDTH = 24
const GAUGE_WIDTH = 10

/**
 * 入力欄の上に、進み具合・作業状態・使用状況の帯を描画するフックを登録する
 *
 * @param on - フックを登録する関数
 */
export const registerBand = (on: On): void => {
  on('ui.render', { component: 'AbovePrompt' }, async ($, e, next) => {
    if (e.props.hasSurvey) {
      return next(e)
    }

    const { Box, Text } = $.ui.resolve(e)
    const current = await read($, progress)
    const measured = await read($, usage)
    const { busySince, now } = await read($, clock)

    const stages = current === null ? [] : STAGES[current.flow]
    const isDone = current?.stage === DONE
    const position = isDone
      ? stages.length
      : Math.min(stages.indexOf(current?.stage ?? '') + 1, stages.length)
    const barFilled = filledCells(
      position / Math.max(1, stages.length),
      BAR_WIDTH,
    )

    const since = current?.startedAt ?? busySince
    const spinner = SPINNER[Math.floor(now / TICK_MS) % SPINNER.length]

    return (
      <Box
        borderStyle="round"
        borderColor="cyan"
        paddingX={1}
        marginTop={1}
        flexDirection="column"
      >
        {current !== null && (
          <Box justifyContent="space-between">
            <Text>
              <Text weight="bold" color="cyan">
                {current.flow}
              </Text>
              <Text dimColor> ・ </Text>
              <Text weight="bold">{current.stage}</Text>
              {current.detail !== undefined && !isDone && (
                <Text> {current.detail}</Text>
              )}
            </Text>
            <Text>
              <Text color={isDone ? 'success' : 'cyan'}>
                {'█'.repeat(barFilled)}
              </Text>
              <Text dimColor>{'░'.repeat(BAR_WIDTH - barFilled)}</Text>
              <Text dimColor>
                {' '}
                {position}/{stages.length}
              </Text>
            </Text>
          </Box>
        )}
        <Box>
          {e.props.isWorking ? (
            <Text color="cyan">
              {spinner} 作業中
              {since !== null && now > since
                ? ` ${formatElapsed(now - since)}`
                : ''}
            </Text>
          ) : (
            <Text dimColor>○ 待機中</Text>
          )}
          {measured?.contextPercent !== undefined && (
            <Text>
              <Text dimColor>{'   '}ctx </Text>
              <Text color={colorOf(measured.contextPercent)}>
                {'▰'.repeat(
                  filledCells(measured.contextPercent / 100, GAUGE_WIDTH),
                )}
              </Text>
              <Text dimColor>
                {'▱'.repeat(
                  GAUGE_WIDTH -
                    filledCells(measured.contextPercent / 100, GAUGE_WIDTH),
                )}
              </Text>
              <Text> {measured.contextPercent}%</Text>
            </Text>
          )}
          {measured?.rateLimits.map(limit => (
            <Text>
              <Text dimColor>
                {'   '}
                {labelOf(limit.kind)}{' '}
              </Text>
              <Text color={colorOf(limit.percentUsed)}>
                {'▰'.repeat(filledCells(limit.percentUsed / 100, GAUGE_WIDTH))}
              </Text>
              <Text dimColor>
                {'▱'.repeat(
                  GAUGE_WIDTH -
                    filledCells(limit.percentUsed / 100, GAUGE_WIDTH),
                )}
              </Text>
              <Text> {limit.percentUsed}%</Text>
              <Text dimColor>{formatReset(limit)}</Text>
            </Text>
          ))}
        </Box>
      </Box>
    )
  })
}
