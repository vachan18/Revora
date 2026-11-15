import { describe, it, expect } from 'vitest'
import { LandingPage } from '../pages/landing'
import { DEMO_FILES, INTELLIGENCE_PILLARS } from '../pages/landing-data'

describe('REVORA Landing Page Component & Design System Verification', () => {
  it('exports LandingPage functional component', () => {
    expect(LandingPage).toBeDefined()
    expect(typeof LandingPage).toBe('function')
  })

  it('matches required product headline and value propositions', () => {
    const source = LandingPage.toString()
    expect(source).toContain('Code reviews that think.')
    expect(source).toContain('Intelligence that protects.')
  })

  it('implements four-stage workflow progression', () => {
    const source = LandingPage.toString()
    expect(source).toContain('GitHub Pull Request')
    expect(source).toContain('Code Analysis')
    expect(source).toContain('REVORA AI')
    expect(source).toContain('Review Findings')
  })

  it('contains verifiable trust pillars without fabricated metrics', () => {
    const source = LandingPage.toString()
    expect(source).toContain('Security Analysis')
    expect(source).toContain('CWE-Based Taxonomy')
    expect(source).toContain('Repository Context')
    expect(source).toContain('Evidence-Backed Recommendations')
    expect(source).toContain('Developer-Controlled Fixes')
    expect(source).toContain('Supported AI Provider Orchestration')
  })

  it('references official Common Weakness Enumeration standards in demo files', () => {
    expect(DEMO_FILES.jwt.cwe).toBe('CWE-347')
    expect(DEMO_FILES.billing.cwe).toBe('CWE-89')
    expect(DEMO_FILES.cache.cwe).toBe('CWE-662')

    expect(DEMO_FILES.jwt.severity).toBe('Critical')
    expect(DEMO_FILES.billing.severity).toBe('High')
    expect(DEMO_FILES.cache.severity).toBe('Medium')
  })

  it('configures four actionable intelligence pillars', () => {
    expect(INTELLIGENCE_PILLARS.length).toBe(4)
    expect(INTELLIGENCE_PILLARS[0].title).toBe('Pinpointed Root Cause Analysis')
    expect(INTELLIGENCE_PILLARS[1].title).toBe('Evidence & Blast Radius Tracing')
    expect(INTELLIGENCE_PILLARS[2].title).toBe('Verified Drop-in Fix Proposals')
    expect(INTELLIGENCE_PILLARS[3].title).toBe('Backwards Compatibility Check')
  })
})
