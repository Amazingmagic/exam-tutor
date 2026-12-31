import { fireEvent, render, screen } from '@testing-library/react'
import { expect, it, vi } from 'vitest'
import { InteractiveDiagram } from './InteractiveDiagram'

const diagram = {
  svg: '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 480 320"></svg>',
  blanks: [
    { id: 'b1', label: '①', x: 48, y: 80, width: 96, height: 32 },
    { id: 'b2', label: '②', x: 240, y: 160, width: 96, height: 32 },
  ],
}

it('renders interactive inputs positioned by diagram coordinates', () => {
  const onChange = vi.fn()
  render(<InteractiveDiagram diagram={diagram} values={{ b1: '3' }} onChange={onChange} />)
  const first = screen.getByLabelText('空格 ①')
  expect(first).toHaveValue('3')
  expect(first).toHaveStyle({ left: '10%', top: '25%', width: '20%', height: '10%' })
  fireEvent.change(first, { target: { value: '4' } })
  expect(onChange).toHaveBeenCalledWith('b1', '4')
})

it('shows read-only values with correctness colors', () => {
  render(
    <InteractiveDiagram
      diagram={diagram}
      values={{ b1: '3', b2: '9' }}
      results={{ b1: true, b2: false }}
      readOnly
    />,
  )
  expect(screen.getByLabelText('空格 ①：3')).toHaveClass('border-emerald-500')
  expect(screen.getByLabelText('空格 ②：9')).toHaveClass('border-rose-500')
})

it('supports wide canvases with horizontal scroll and dense input sizing', () => {
  const wideDiagram = {
    svg: '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 720 320"></svg>',
    blanks: Array.from({ length: 9 }, (_, index) => ({
      id: `b${index + 1}`, label: String(index + 1),
      x: 20 + index * 75, y: 100, width: 50, height: 32,
    })),
  }
  render(<InteractiveDiagram diagram={wideDiagram} values={{}} />)
  const group = screen.getByRole('group', { name: '图形填空题' })
  expect(group).toHaveStyle({ maxWidth: '720px', minWidth: '612px', aspectRatio: '720 / 320' })
  expect(group.parentElement).toHaveClass('overflow-x-auto')
  expect(screen.getByLabelText('空格 1')).toHaveClass('text-[11px]')
})
