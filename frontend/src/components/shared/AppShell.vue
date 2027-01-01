<script setup lang="ts">
import { IconMoon, IconWaveSine } from '@tabler/icons-vue'
import { watchEffect } from 'vue'
import { useI18n } from 'vue-i18n'
import UndoNote from '@/components/calc/UndoNote.vue'
import AppLogo from '@/components/shared/AppLogo.vue'
import StatusChip from '@/components/shared/StatusChip.vue'
import { Toaster } from '@/components/ui/sonner'
import { TooltipProvider } from '@/components/ui/tooltip'
import { useApiHealth } from '@/composables/useApiHealth'
import { useMotion } from '@/composables/useMotion'
import { useTheme } from '@/composables/useTheme'
import { language } from '@/i18n'

// The app bar of the calculator look: the app's name and a short line under it, then the controls every app has,
// each a word beside its icon: the language, dark mode and the motion switch. On a phone the name keeps its own
// line and the controls stay on one row under it: the icons and the line under the name step aside, the words stay.
defineProps<{ subtitle?: string }>()

const { t } = useI18n()
const { isDark, toggle } = useTheme()
const motion = useMotion()
const health = useApiHealth()

const languages = [
  { value: 'en', short: 'EN', name: 'shell.english' },
  { value: 'es', short: 'ES', name: 'shell.spanish' },
] as const

watchEffect(() => {
  document.title = t('app.title')
})
</script>

<template>
  <div class="@container flex min-h-dvh flex-col">
    <header class="border-b border-border bg-background">
      <div class="shell-wrap flex flex-wrap items-center gap-x-3.5 gap-y-2 py-2 @min-[701px]:min-h-15">
        <div class="mr-auto flex min-w-0 items-center gap-3">
          <AppLogo />
          <div class="min-w-0">
            <!-- The title wraps on a narrow phone rather than being cut. -->
            <h1 class="text-heading-compact text-balance">{{ t('app.title') }}</h1>
            <p v-if="subtitle" class="text-label font-normal text-subtle-foreground @max-[700px]:hidden">{{ subtitle }}</p>
          </div>
          <!-- Always present, so a screen reader announces the words when they arrive: a live region that appears
               already filled is often skipped. -->
          <div role="status" class="flex">
            <StatusChip
              v-if="health !== 'checking'"
              data-testid="api-status"
              :tone="health === 'connected' ? 'success' : 'danger'"
              :label="t(health === 'connected' ? 'shell.apiConnected' : 'shell.apiUnreachable')"
            />
          </div>
        </div>
        <div class="flex flex-nowrap items-center gap-2 @max-[700px]:w-full @max-[700px]:gap-1.5" data-testid="shell-controls">
          <slot name="controls" />
          <div class="seg" role="group" :aria-label="t('shell.language')">
            <button
              v-for="item in languages"
              :key="item.value"
              type="button"
              :aria-pressed="language === item.value"
              :aria-label="`${item.short}, ${t(item.name)}`"
              @click="language = item.value"
            >
              {{ item.short }}
            </button>
          </div>
          <button type="button" class="tbtn" :aria-pressed="isDark" :aria-label="t('shell.dark')" @click="toggle">
            <IconMoon class="ic @max-[700px]:hidden" aria-hidden="true" />{{ t('shell.dark') }}
          </button>
          <button type="button" class="tbtn" :aria-pressed="motion.isOn.value" :aria-label="t('shell.motion')" @click="motion.toggle">
            <IconWaveSine class="ic @max-[700px]:hidden" aria-hidden="true" />{{ t('shell.motion') }}
          </button>
        </div>
      </div>
    </header>
    <main class="flex-1">
      <TooltipProvider>
        <slot />
      </TooltipProvider>
    </main>
    <footer v-if="$slots.footer" class="shell-wrap py-9 text-label font-normal text-subtle-foreground">
      <slot name="footer" />
    </footer>
    <UndoNote />
    <Toaster :theme="isDark ? 'dark' : 'light'" />
  </div>
</template>
