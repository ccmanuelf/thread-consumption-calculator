<script setup lang="ts">
import { MoonIcon, SunIcon } from '@lucide/vue'
import { watchEffect } from 'vue'
import { useI18n } from 'vue-i18n'
import StatusChip from '@/components/shared/StatusChip.vue'
import { Button } from '@/components/ui/button'
import { Toaster } from '@/components/ui/sonner'
import { ToggleGroup, ToggleGroupItem } from '@/components/ui/toggle-group'
import { TooltipProvider } from '@/components/ui/tooltip'
import { useApiHealth } from '@/composables/useApiHealth'
import { useTheme } from '@/composables/useTheme'
import { units } from '@/composables/useUnits'
import { language } from '@/i18n'

const { t } = useI18n()
const { isDark, toggle } = useTheme()
const health = useApiHealth()

watchEffect(() => {
  document.title = t('app.title')
})
</script>

<template>
  <div class="flex min-h-dvh flex-col">
    <header class="flex h-12 items-center gap-4 border-b border-border bg-card px-4">
      <h1 class="text-heading-compact">{{ t('app.title') }}</h1>
      <div class="ml-auto flex items-center gap-2">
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
        <ToggleGroup
          v-model="language"
          type="single"
          variant="outline"
          size="sm"
          :aria-label="t('shell.language')"
        >
          <ToggleGroupItem value="en" :aria-label="t('shell.english')">
            EN
          </ToggleGroupItem>
          <ToggleGroupItem value="es" :aria-label="t('shell.spanish')">
            ES
          </ToggleGroupItem>
        </ToggleGroup>
        <Button
          variant="ghost"
          size="icon"
          :aria-label="t(isDark ? 'shell.toLight' : 'shell.toDark')"
          @click="toggle"
        >
          <SunIcon v-if="isDark" />
          <MoonIcon v-else />
        </Button>
      </div>
    </header>
    <!-- The units switch and the team-mode account controls sit in their own bar, so the app bar keeps the
         starter's fit at phone width: title, API status, language and theme. -->
    <div class="flex flex-wrap items-center justify-end gap-2 border-b border-border bg-card px-4 py-2">
      <slot name="actions" />
      <ToggleGroup
        v-model="units"
        type="single"
        variant="outline"
        size="sm"
        :aria-label="t('shell.units')"
        data-testid="units"
      >
        <ToggleGroupItem value="us" :aria-label="t('shell.us')">
          yd · lb
        </ToggleGroupItem>
        <ToggleGroupItem value="metric" :aria-label="t('shell.metric')">
          m · g
        </ToggleGroupItem>
      </ToggleGroup>
    </div>
    <main class="flex-1 p-4">
      <TooltipProvider>
        <slot />
      </TooltipProvider>
    </main>
    <Toaster :theme="isDark ? 'dark' : 'light'" />
  </div>
</template>
