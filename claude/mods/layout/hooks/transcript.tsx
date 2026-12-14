import { atom, read } from 'claude-code'

import type { On } from './on'

// atomは使うファイルの中で定義しないとvalidateが状態を追えないため、ファイルごとに定義する
// 値の形を変えたら、同じキーを定義している全ファイルでshapeのタグを揃えて変える
const separators = atom(
  { plugin: 'layout', key: 'separators' } as const,
  {},
  { shape: 'separators-1' },
)

const BAR_MAX_ROWS = 500
const SEPARATOR_MAX_COLUMNS = 500

/**
 * 投稿のカード・返答の縦線・コードブロックの枠・段階の区切り線を描画するフックを登録する
 *
 * @param on - フックを登録する関数
 */
export const registerTranscript = (on: On): void => {
  on(
    'ui.render',
    { component: 'UserMessage', props: { origin: { kind: 'composer' } } },
    ($, e) => {
      const { Box, Text } = $.ui.resolve(e)

      // 標準の行は上マージンと❯を含むため、next(e)で包まず本文だけを描画する
      // 下は返答の先頭の空行で1行空くので、上にも1行空けて揃える
      return (
        <Box borderStyle="round" paddingX={1} marginTop={1}>
          <Text>{e.props.text}</Text>
        </Box>
      )
    },
  )

  on('ui.render', { component: 'AssistantMessage' }, async ($, e, next) => {
    const { Box, Text } = $.ui.resolve(e)

    // 端末のBoxには片側だけの枠線が無く、背景色では1マスより細くできないため、左半分を塗る▌を縦に並べる
    // 返答の行数は折り返しで変わるので、多めに並べて返答の高さではみ出た分を隠す
    // 返答は前の行との間の空行から始まるため、線の1行目は空ける
    return (
      <Box>
        <Box
          position="absolute"
          top={0}
          left={0}
          width={1}
          height="100%"
          overflow="hidden"
        >
          <Text color="cyan">{'\n' + '▌\n'.repeat(BAR_MAX_ROWS)}</Text>
        </Box>
        <Box marginLeft={2} flexGrow={1} flexDirection="column">
          {await next(e)}
        </Box>
      </Box>
    )
  })

  on('ui.render', { component: 'CodeBlock' }, async ($, e, next) => {
    const { Box, Text } = $.ui.resolve(e)

    return (
      <Box
        flexDirection="column"
        borderStyle="round"
        borderDimColor
        paddingX={1}
      >
        <Text color="cyan">{e.props.language === '' ? 'text' : e.props.language}</Text>
        {await next(e)}
      </Box>
    )
  })

  on('ui.render', { component: 'Placed' }, async ($, e, next) => {
    const label = (await read($, separators))[e.props.id]
    if (label === undefined) {
      return next(e)
    }

    const { Box, Text } = $.ui.resolve(e)

    return (
      <Box marginY={1}>
        <Text color="cyan">──────────── {label} </Text>
        {/* 端末の幅は描画時まで分からないため、多めに並べて残りの幅ではみ出た分を切り捨てる */}
        <Box flexGrow={1} overflow="hidden">
          <Text color="cyan" wrap="clip">
            {'─'.repeat(SEPARATOR_MAX_COLUMNS)}
          </Text>
        </Box>
      </Box>
    )
  })
}
