import type { Ref } from 'vue'
import { onBeforeUnmount, onMounted } from 'vue'

// On a phone, a card that grows when a chip or a warning appears pushes the page down under the user's thumb. This
// holds the card at the tallest height it has had at this width, so it never shrinks back and jumps again. A new
// width (a turned phone, a resized window) starts over. Wider than `maxWidth`, the card sizes itself freely.
export function useStableHeight(element: Ref<HTMLElement | null>, maxWidth = 700) {
  let tallest = 0
  let width = 0
  let observer: ResizeObserver | undefined

  function hold() {
    const el = element.value
    if (!el)
      return
    const w = el.parentElement?.clientWidth ?? el.clientWidth
    if (!w || w > maxWidth) {
      el.style.minHeight = ''
      tallest = 0
      width = w
      return
    }
    if (w !== width) {
      width = w
      tallest = 0
      el.style.minHeight = ''
    }
    // The exact height, fractions included: offsetHeight rounds, and a card held at 310px instead of its 310.375px
    // would still move by a fraction of a pixel.
    const height = el.getBoundingClientRect().height
    if (height > tallest) {
      tallest = height
      el.style.minHeight = `${height}px`
    }
  }

  onMounted(() => {
    if (typeof ResizeObserver !== 'function' || !element.value)
      return
    observer = new ResizeObserver(hold)
    observer.observe(element.value)
    if (element.value.parentElement)
      observer.observe(element.value.parentElement)
  })
  onBeforeUnmount(() => observer?.disconnect())

  return { hold }
}
