import { lazy, Suspense, useEffect } from 'react'
import { BrowserRouter, Navigate, Route, Routes, useLocation } from 'react-router-dom'
import { AuthProvider } from './auth/AuthProvider'
import { ThemeProvider } from './auth/ThemeProvider'
import { AppLayout } from './components/AppLayout'
import { RequireAuth } from './components/RequireAuth'
import { LoadingState } from './components/States'
import {
  AboutPage,
  LandingPage,
  LoginPage,
  MethodologyPage,
  NotFoundPage,
  RegisterPage,
} from './pages/PublicPages'

const DashboardPage = lazy(() => import('./pages/DashboardPage').then((module) => ({ default: module.DashboardPage })))
const CalculatorPage = lazy(() => import('./pages/CalculatorActivityPages').then((module) => ({ default: module.CalculatorPage })))
const ActivityPage = lazy(() => import('./pages/CalculatorActivityPages').then((module) => ({ default: module.ActivityPage })))
const HistoryPage = lazy(() => import('./pages/HistoryAnalyticsPages').then((module) => ({ default: module.HistoryPage })))
const AnalyticsPage = lazy(() => import('./pages/HistoryAnalyticsPages').then((module) => ({ default: module.AnalyticsPage })))
const RecommendationsPage = lazy(() => import('./pages/InsightsPages').then((module) => ({ default: module.RecommendationsPage })))
const AssistantPage = lazy(() => import('./pages/InsightsPages').then((module) => ({ default: module.AssistantPage })))
const ProfilePage = lazy(() => import('./pages/InsightsPages').then((module) => ({ default: module.ProfilePage })))

export default function App() {
  return (
    <ThemeProvider>
      <AuthProvider>
        <BrowserRouter>
          <ScrollToTop />
          <Suspense fallback={<main className="route-loading"><LoadingState label="Opening EcoTrack" /></main>}>
            <Routes>
              <Route path="/" element={<LandingPage />} />
              <Route path="/login" element={<LoginPage />} />
              <Route path="/register" element={<RegisterPage />} />
              <Route path="/about" element={<AboutPage />} />
              <Route path="/methodology" element={<MethodologyPage />} />
              <Route
                path="/app"
                element={
                  <RequireAuth>
                    <AppLayout />
                  </RequireAuth>
                }
              >
                <Route index element={<Navigate to="dashboard" replace />} />
                <Route path="dashboard" element={<DashboardPage />} />
                <Route path="calculator" element={<CalculatorPage />} />
                <Route path="activities/new" element={<ActivityPage />} />
                <Route path="history" element={<HistoryPage />} />
                <Route path="analytics" element={<AnalyticsPage />} />
                <Route path="recommendations" element={<RecommendationsPage />} />
                <Route path="assistant" element={<AssistantPage />} />
                <Route path="profile" element={<ProfilePage />} />
              </Route>
              <Route path="*" element={<NotFoundPage />} />
            </Routes>
          </Suspense>
        </BrowserRouter>
      </AuthProvider>
    </ThemeProvider>
  )
}

function ScrollToTop() {
  const { pathname } = useLocation()

  useEffect(() => {
    window.scrollTo(0, 0)
  }, [pathname])

  return null
}
