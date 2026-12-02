import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Mail, ArrowLeft, Info } from 'lucide-react'

export default function ForgotPassword() {
  const [email, setEmail] = useState('')
  const [submitted, setSubmitted] = useState(false)
  const [error, setError] = useState('')

  const handleSubmit = (e) => {
    e.preventDefault()
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim())) {
      setError('Please enter a valid email address.')
      return
    }
    setError('')
    setSubmitted(true)
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-[#090B10] px-4 py-10 text-[#F5F5F7]">
      <div className="w-full max-w-md rounded-2xl border border-[#252C3A] bg-[#151A24] p-7 shadow-2xl">
        <h1 className="text-lg font-semibold text-[#F5F5F7]">Reset Password</h1>
        <p className="mt-1 text-xs text-[#969EAD]">
          Password recovery instructions for your AssistantOS account.
        </p>

        {error && (
          <div
            role="alert"
            className="mt-4 rounded-lg border border-rose-500/30 bg-rose-500/10 px-3.5 py-2.5 text-xs text-rose-300"
          >
            {error}
          </div>
        )}

        {submitted ? (
          <div className="mt-5 rounded-xl border border-amber-500/30 bg-amber-500/10 p-4 text-xs leading-relaxed text-amber-200">
            <div className="mb-1.5 flex items-center gap-2 font-medium">
              <Info className="h-4 w-4" />
              <span>Email delivery is not configured</span>
            </div>
            Outbound SMTP/email delivery is not configured on this local server. Please contact your
            workspace administrator to reset your password safely.
          </div>
        ) : (
          <form onSubmit={handleSubmit} className="mt-5 space-y-4">
            <div>
              <label className="mb-1.5 block text-xs font-medium text-[#969EAD]">Email address</label>
              <div className="relative">
                <Mail className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-[#969EAD]" />
                <input
                  type="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="you@example.com"
                  className="w-full rounded-lg border border-[#252C3A] bg-[#10131B] py-2 pl-9 pr-3 text-sm text-[#F5F5F7] placeholder:text-[#969EAD] focus:border-[#8B7CFF] focus:outline-none"
                />
              </div>
            </div>
            <button
              type="submit"
              className="w-full rounded-lg bg-[#8B7CFF] py-2.5 text-sm font-medium text-white transition hover:bg-[#7A69F5]"
            >
              Request Reset Instructions
            </button>
          </form>
        )}

        <Link
          to="/login"
          className="mt-5 inline-flex items-center gap-1.5 text-xs text-[#6EA8FE] hover:underline"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          Back to Sign In
        </Link>
      </div>
    </div>
  )
}
