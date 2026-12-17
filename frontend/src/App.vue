<script setup lang="ts">
import type { Me, SettingsAnswer } from '@/api'
import { computed, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import AppShell from '@/components/shared/AppShell.vue'
import { Button } from '@/components/ui/button'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { api, atLeast } from '@/api'
import AccountsScreen from '@/screens/AccountsScreen.vue'
import GuideScreen from '@/screens/GuideScreen.vue'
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
const showsAccounts = computed(() => me.value?.mode === 'team' && role.value === 'admin')
const tab = ref('')
const savedScreen = ref<InstanceType<typeof SavedScreen> | null>(null)

async function loadSettings() {
  settings.value = await api.settings()
}

async function load() {
  failed.value = false
  try {
    me.value = await api.me()
    if (signedIn.value) {
      await loadSettings()
      tab.value = canRun.value ? 'run' : 'saved'
    }
  }
  catch {
    failed.value = true
  }
}

async function signOut() {
  await api.signOut()
  settings.value = null
  await load()
}

onMounted(load)
</script>

<template>
  <AppShell>
    <template #actions>
      <span v-if="me?.mode === 'team' && signedIn" class="text-muted-foreground" data-testid="who">
        {{ t('app.signedInAs', { user: me.user, role: me.role }) }}
      </span>
      <Button v-if="me?.mode === 'team' && signedIn" size="sm" variant="ghost" @click="signOut">
        {{ t('app.signOut') }}
      </Button>
    </template>

    <p v-if="failed" role="alert" class="text-destructive">
      {{ t('app.loadFailed') }}
    </p>
    <SignIn v-else-if="me && !signedIn" :needs-admin="me.needs_admin" @signed-in="load" />
    <Tabs v-else-if="me && settings" v-model="tab" :unmount-on-hide="false">
      <TabsList class="max-w-full flex-wrap group-data-horizontal/tabs:h-auto">
        <TabsTrigger v-if="canRun" value="run">
          {{ t('tabs.run') }}
        </TabsTrigger>
        <TabsTrigger value="saved">
          {{ t('tabs.saved') }}
        </TabsTrigger>
        <TabsTrigger value="settings">
          {{ t('tabs.settings') }}
        </TabsTrigger>
        <TabsTrigger v-if="showsAccounts" value="accounts">
          {{ t('tabs.accounts') }}
        </TabsTrigger>
        <TabsTrigger value="guide">
          {{ t('tabs.guide') }}
        </TabsTrigger>
      </TabsList>
      <TabsContent v-if="canRun" value="run">
        <RunScreen
          :settings="settings.settings"
          :can-change-for-one-run="canChange"
          :can-approve="canChange"
          @saved="savedScreen?.refresh()"
          @approved="loadSettings"
        />
      </TabsContent>
      <TabsContent value="saved">
        <SavedScreen ref="savedScreen" :can-approve="canChange" @approved="loadSettings" />
      </TabsContent>
      <TabsContent value="settings">
        <SettingsScreen :answer="settings" @saved="loadSettings" />
      </TabsContent>
      <TabsContent v-if="showsAccounts" value="accounts">
        <AccountsScreen />
      </TabsContent>
      <TabsContent value="guide">
        <GuideScreen />
      </TabsContent>
    </Tabs>
  </AppShell>
</template>
