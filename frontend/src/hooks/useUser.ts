import { useContext } from 'react'
import { UserContext, type UserContextValue } from '@/context/user-context-def'

export const useUser = (): UserContextValue => useContext(UserContext)
