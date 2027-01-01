<script setup lang="ts">
import type { Me, SettingsAnswer } from '@/api'
import { IconRuler2 } from '@tabler/icons-vue'
import { computed, nextTick, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import AppShell from '@/components/shared/AppShell.vue'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { api, atLeast } from '@/api'
import { newVisit } from '@/composables/useQuickCheck'
import { units } from '@/composables/useUnits'
import AccountsScreen from '@/screens/AccountsScreen.vue'
import GuideScreen from '@/screens/GuideScreen.vue'
import QuickScreen from '@/screens/QuickScreen.vue'
import RunScreen from '@/screens/RunScreen.vue'
import SavedScreen from '@/screens/SavedScreen.vue'
import SettingsScreen from '@/screens/SettingsScreen.vue'
import SignIn from '@/screens/SignIn.vue'

const { t } = useI18n()
const me = ref<Me | null>(null)
const settings = ref<SettingsAnswer | null>(null)
const failed = ref(false)
const role = computed(() => me.value?.role ?? null)
const signedIn = computed(() => me.value !== null && me.value.user !== null)
const canRun = computed(() => atLeast(role.value, 'creator'))
const canChange = computed(() => atLeast(role.value, 'poweruser'))
// The public demo (README › Public demo): nobody signs in, the shared settings stay as shipped, and each browser's own
// runs are kept only on the demo's free host, which loses its disk on sleep, restart and redeploy.
const demo = computed(() => me.value?.demo === true)
const showsAccounts = computed(() => me.value?.mode === 'team' && role.value === 'admin' && !demo.value)
const canApprove = computed(() => canChange.value && !demo.value)
const tab = ref('')
const savedScreen = ref<InstanceType<typeof SavedScreen> | null>(null)
const runScreen = ref<InstanceType<typeof RunScreen> | null>(null)
const metric = computed(() => units.value === 'metric')

async function loadSettings() {
  settings.value = await api.settings()
}

async function load() {
  failed.value = false
  try {
    me.value = await api.me()
    if (signedIn.value) {
      await loadSettings()
      // The quick check is the first screen for every role (the owner's word of Dec 23, 2026: "Yes, for every role").
      tab.value = 'quick'
    }
  }
  catch {
    failed.value = true
  }
}

// "Open the full planner": Calculate takes the quick check's order as its own, then opens.
async function openPlanner(order: Parameters<NonNullable<typeof runScreen.value>['fill']>[0]) {
  runScreen.value?.fill(order)
  tab.value = 'run'
  await nextTick()
  window.scrollTo({ top: 0 })
}

async function signOut() {
  await api.signOut()
  settings.value = null
  newVisit()
  await load()
}

onMounted(load)
</script>

<template>
  <AppShell :subtitle="t('app.subtitle')">
    <template #controls>
      <!-- At the narrowest phone widths the app bar has no room for one more switch, so it moves to the tab row. -->
      <div class="seg @max-[361px]:hidden" role="group" :aria-label="t('shell.units')" data-testid="units">
        <button type="button" :aria-pressed="!metric" :aria-label="`yd · lb, ${t('shell.us')}`" @click="units = 'us'">
          <IconRuler2 class="ic @max-[700px]:hidden" aria-hidden="true" /><span class="@max-[700px]:hidden">yd · lb</span><span class="@min-[701px]:hidden">yd</span>
        </button>
        <button type="button" :aria-pressed="metric" :aria-label="`m · g, ${t('shell.metric')}`" @click="units = 'metric'">
          <span class="@max-[700px]:hidden">m · g</span><span class="@min-[701px]:hidden">m</span>
        </button>
      </div>
    </template>

    <p v-if="demo" class="shell-wrap pt-3 text-body font-medium" data-testid="demo-line">
      {{ t('app.demo') }}
    </p>
    <p v-if="demo" class="shell-wrap pt-1 text-body" data-testid="demo-line-2">
      {{ t('app.demoServer') }}
    </p>
    <p v-if="failed" role="alert" class="shell-wrap pt-5 text-destructive">
      {{ t('app.loadFailed') }}
    </p>
    <div v-else-if="me && !signedIn" class="shell-wrap pt-5">
      <SignIn :needs-admin="me.needs_admin" @signed-in="load" />
    </div>
    <Tabs v-else-if="me && settings" v-model="tab" :unmount-on-hide="false">
      <div class="shell-wrap tabbar">
        <TabsList class="max-w-full flex-wrap justify-start group-data-horizontal/tabs:h-auto">
          <TabsTrigger value="quick">{{ t('tabs.quick') }}</TabsTrigger>
          <TabsTrigger v-if="canRun" value="run">{{ t('tabs.run') }}</TabsTrigger>
          <TabsTrigger value="saved">{{ t('tabs.saved') }}</TabsTrigger>
          <TabsTrigger value="settings">{{ t('tabs.settings') }}</TabsTrigger>
          <TabsTrigger v-if="showsAccounts" value="accounts">{{ t('tabs.accounts') }}</TabsTrigger>
          <TabsTrigger value="guide">{{ t('tabs.guide') }}</TabsTrigger>
        </TabsList>
        <div class="seg @min-[361px]:hidden" role="group" :aria-label="t('shell.units')" data-testid="units-narrow">
          <button type="button" :aria-pressed="!metric" :aria-label="`yd · lb, ${t('shell.us')}`" @click="units = 'us'">yd · lb</button>
          <button type="button" :aria-pressed="metric" :aria-label="`m · g, ${t('shell.metric')}`" @click="units = 'metric'">m · g</button>
        </div>
        <span v-if="!demo" class="who" data-testid="who">
          {{ me.mode === 'solo' ? t('app.solo') : t('app.signedInAs', { user: me.user, role: t(`calc.role.${me.role}`) }) }}
        </span>
        <button v-if="me.mode === 'team'" type="button" class="obtn" @click="signOut">{{ t('app.signOut') }}</button>
      </div>
      <TabsContent value="quick">
        <!-- Drawn only while open: its order lives in useQuickCheck, so it comes back as it was left. -->
        <QuickScreen v-if="tab === 'quick'" :settings="settings.settings" :can-run="canRun" @open-planner="openPlanner" @open-saved="tab = 'saved'" />
      </TabsContent>
      <TabsContent v-if="canRun" value="run">
        <RunScreen
          ref="runScreen"
          :settings="settings.settings"
          :can-change-for-one-run="canChange"
          :can-approve="canApprove"
          @saved="savedScreen?.refresh()"
          @approved="loadSettings"
        />
      </TabsContent>
      <TabsContent value="saved">
        <SavedScreen ref="savedScreen" :can-approve="canApprove" :solo="me.mode === 'solo'" @approved="loadSettings" />
      </TabsContent>
      <TabsContent value="settings">
        <div class="shell-wrap pt-5"><SettingsScreen :answer="settings" :solo="me.mode === 'solo'" :demo="demo" @saved="loadSettings" /></div>
      </TabsContent>
      <TabsContent v-if="showsAccounts" value="accounts">
        <div class="shell-wrap pt-5"><AccountsScreen /></div>
      </TabsContent>
      <TabsContent value="guide">
        <div class="shell-wrap pt-5"><GuideScreen :role="me.role" /></div>
      </TabsContent>
    </Tabs>
    <template #footer>
      {{ t('app.footer') }}
    </template>
  </AppShell>
</template>

<style scoped>
.tabbar { display: flex; flex-wrap: wrap; align-items: center; gap: 8px 14px; padding-top: 14px; }
.who { margin-left: auto; font-size: 14px; color: var(--muted-foreground); }
/* On a phone each tab is a full tap target. */
@container (max-width: 700px) { .tabbar :deep([data-slot="tabs-trigger"]) { min-height: 44px; padding-inline: 10px; } }
</style>
