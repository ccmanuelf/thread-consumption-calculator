<script setup lang="ts">
import type { Account, Role } from '@/api'
import { computed, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { toast } from 'vue-sonner'
import Field from '@/components/shared/Field.vue'
import NativeSelect from '@/components/shared/NativeSelect.vue'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { api, ApiError } from '@/api'

const { t } = useI18n()
const roles: Role[] = ['reader', 'creator', 'poweruser', 'admin']
// Role names as people read them (PowerUser), never the stored code (poweruser).
const roleOptions = computed(() => roles.map(r => ({ value: r, label: t(`calc.role.${r}`) })))
const accounts = ref<Account[]>([])
const passwords = ref<Record<number, string>>({})
const newUser = ref({ username: '', password: '', role: 'creator' as Role })

async function refresh() {
  accounts.value = await api.users()
}

async function attempt(action: () => Promise<unknown>, done: string) {
  try {
    await action()
    toast.success(done)
  }
  catch (error) {
    toast.error(error instanceof ApiError ? error.problems.join(' ') : String(error))
  }
  await refresh()
}

function add() {
  const { username, password, role } = newUser.value
  return attempt(async () => {
    await api.addUser(username.trim(), password, role)
    newUser.value = { username: '', password: '', role: 'creator' }
  }, t('accounts.added', { name: username.trim() }))
}

function setRole(account: Account, role: string) {
  return attempt(() => api.changeUser(account.id, { role: role as Role }), t('accounts.changed', { name: account.username }))
}

function setActive(account: Account, active: boolean) {
  return attempt(() => api.changeUser(account.id, { active }), t('accounts.changed', { name: account.username }))
}

function setPassword(account: Account) {
  const password = passwords.value[account.id] ?? ''
  return attempt(async () => {
    await api.changeUser(account.id, { password })
    passwords.value[account.id] = ''
  }, t('accounts.changed', { name: account.username }))
}

onMounted(refresh)
</script>

<template>
  <div class="flex flex-col gap-4">
    <div class="overflow-x-auto rounded-md border border-border bg-card">
      <table class="w-full text-body" data-testid="accounts">
        <thead class="border-b border-border text-left text-muted-foreground">
          <tr>
            <th class="px-3 py-1">{{ t('accounts.username') }}</th>
            <th class="px-3 py-1">{{ t('accounts.role') }}</th>
            <th class="px-3 py-1">{{ t('accounts.active') }}</th>
            <th class="px-3 py-1">{{ t('accounts.newPassword') }}</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="account in accounts" :key="account.id" class="border-b border-border last:border-0">
            <td class="px-3 py-1">{{ account.username }}</td>
            <td class="px-3 py-1">
              <NativeSelect
                :model-value="account.role"
                class="w-40 shrink-0"
                :aria-label="t('accounts.roleOf', { name: account.username })"
                :options="roleOptions"
                @update:model-value="setRole(account, $event)"
              />
            </td>
            <td class="px-3 py-1">
              <!-- On a phone the box sits in a 44 px label, so a tap anywhere on it ticks the box. -->
              <label class="inline-grid cursor-pointer place-items-center @max-[700px]:size-11" data-testid="active-target">
                <input
                  type="checkbox"
                  class="@max-[700px]:size-5"
                  :checked="account.active"
                  :aria-label="t('accounts.activeOf', { name: account.username })"
                  @change="setActive(account, ($event.target as HTMLInputElement).checked)"
                >
              </label>
            </td>
            <td class="px-3 py-1">
              <div class="flex gap-1">
                <Input v-model="passwords[account.id]" type="password" autocomplete="new-password" class="w-48" :aria-label="t('accounts.passwordOf', { name: account.username })" />
                <Button size="sm" @click="setPassword(account)">
                  {{ t('accounts.setPassword') }}
                </Button>
              </div>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
    <form class="flex flex-wrap items-end gap-3" @submit.prevent="add">
      <Field v-slot="{ id }" :label="t('accounts.username')">
        <Input :id="id" v-model="newUser.username" class="w-48" />
      </Field>
      <Field v-slot="{ id }" :label="t('accounts.password')">
        <Input :id="id" v-model="newUser.password" type="password" autocomplete="new-password" class="w-48" />
      </Field>
      <Field v-slot="{ id }" :label="t('accounts.role')">
        <NativeSelect :id="id" v-model="newUser.role" class="w-40" :options="roleOptions" />
      </Field>
      <Button variant="primary" type="submit">
        {{ t('accounts.add') }}
      </Button>
    </form>
    <p class="text-muted-foreground">
      {{ t('accounts.passwordRule') }}
    </p>
  </div>
</template>
