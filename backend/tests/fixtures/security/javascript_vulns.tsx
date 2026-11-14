// Controlled JavaScript & TypeScript Test Fixture for Static Security Scanners
import React from 'react'

export const InsecureComponent = ({ userInput, userHtml }: { userInput: string; userHtml: string }) => {
  // DOM XSS via dangerouslySetInnerHTML (ESLint react/no-danger)
  const renderDanger = () => {
    return <div dangerouslySetInnerHTML={{ __html: userHtml }} />
  }

  // DOM XSS via direct innerHTML manipulation (ESLint dom-xss-inner-html)
  const injectHtml = (element: HTMLElement) => {
    element.innerHTML = userInput
  }

  // Dangerous eval call (ESLint no-eval)
  const evaluateInput = (expression: string) => {
    return eval(expression)
  }

  // Prototype pollution via __proto__ (ESLint prototype-pollution)
  const pollutePrototype = (key: string, value: any) => {
    const target: any = {}
    target.__proto__[key] = value
  }

  // Live Stripe secret API key (Secret Scanner REV-SEC-STRIPE-KEY)
  const STRIPE_SECRET = "sk_live_1234567890abcdefghijklmnopqrstuv"

  return (
    <div>
      {renderDanger()}
    </div>
  )
}

