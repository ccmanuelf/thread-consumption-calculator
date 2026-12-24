<script setup lang="ts">
import { IconArrowBackUp } from '@tabler/icons-vue'
import { nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { noteElement, useUndoNote } from '@/composables/useUndoNote'

// The undo note (rule 14). Put one in the app; any screen shows it through useUndoNote().show().
const { t } = useI18n()
const note = useUndoNote()
const button = ref<HTMLButtonElement | null>(null)
const box = ref<HTMLElement | null>(null)

watch(note.current, async (request) => {
  if (request && !request.keepFocus) {
    await nextTick()
    button.value?.focus()
  }
})

onMounted(() => (noteElement.value = box.value))
onBeforeUnmount(() => (noteElement.value = null))

function focusLeft(event: FocusEvent) {
  if (!box.value?.contains(event.relatedTarget as Node | null))
    note.release()
}
</script>

<template>
  <div
    ref="box"
    class="toast"
    :class="{ show: note.current.value }"
    role="status"
    data-testid="undo-note"
    @mouseenter="note.hold"
    @mouseleave="note.release"
    @focusin="note.hold"
    @focusout="focusLeft"
    @keydown.escape="note.close()"
  >
    <span>{{ note.current.value?.text }}</span>
    <button
      v-if="note.current.value"
      ref="button"
      type="button"
      :aria-label="note.current.value.undoLabel"
      @click="note.undo"
    >
      <IconArrowBackUp class="ic" aria-hidden="true" />{{ t('calc.undo') }}
    </button>
  </div>
</template>

<style scoped>
.toast { position: fixed; left: 50%; bottom: 20px; width: max-content; max-width: calc(100vw - 24px); z-index: 20; display: flex; align-items: center; gap: 14px; background: var(--foreground); color: var(--background); border-radius: 12px; padding: 6px 6px 6px 16px; box-shadow: var(--shadow-pop); font-size: 15px; font-weight: 600; transform: translate(-50%, calc(12px * var(--motion-scale))); opacity: 0; visibility: hidden; transition: transform var(--duration-base) var(--ease-out), opacity var(--duration-base), visibility 0s linear var(--duration-base); }
.toast.show { transform: translate(-50%, 0); opacity: 1; visibility: visible; transition: transform var(--duration-base) var(--ease-out), opacity var(--duration-base); }
.toast button { display: inline-flex; align-items: center; gap: 6px; flex: none; white-space: nowrap; border: 0; background: var(--background); color: var(--foreground); border-radius: 8px; min-height: 40px; padding: 0 16px; font-weight: 700; font-size: 15px; cursor: pointer; }
.toast button:hover { background: var(--secondary); }
@container (max-width: 700px) { .toast button { min-height: 44px; } }
</style>
