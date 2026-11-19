import { FormEvent, ReactNode, useEffect, useState } from "react";

const doctorImage =
  "https://images.unsplash.com/photo-1659353888906-adb3e0041693?crop=entropy&cs=tinysrgb&fit=crop&fm=jpg&q=88&w=1200";

function Icon({
  children,
  size = 22,
  className = "",
}: {
  children: ReactNode;
  size?: number;
  className?: string;
}) {
  return (
    <svg
      aria-hidden="true"
      className={className}
      fill="none"
      height={size}
      viewBox="0 0 24 24"
      width={size}
      xmlns="http://www.w3.org/2000/svg"
    >
      {children}
    </svg>
  );
}

const services = [
  {
    title: "Терапия",
    text: "Диагностика, лечение и профилактика заболеваний для взрослых.",
    color: "bg-[#e7f4ef]",
    icon: (
      <Icon size={28}>
        <path
          d="M12 21s-7-4.4-7-10a4 4 0 0 1 7-2.5A4 4 0 0 1 19 11c0 5.6-7 10-7 10Z"
          stroke="currentColor"
          strokeWidth="1.7"
        />
        <path
          d="M8.5 13h2l1-2.2 1.6 4.2 1-2H16"
          stroke="currentColor"
          strokeLinecap="round"
          strokeLinejoin="round"
          strokeWidth="1.7"
        />
      </Icon>
    ),
  },
  {
    title: "Педиатрия",
    text: "Забота о здоровье ребёнка с первых дней жизни до 18 лет.",
    color: "bg-[#fff1d8]",
    icon: (
      <Icon size={28}>
        <path
          d="M8 10V8a4 4 0 0 1 8 0v2M6 10h12v9H6v-9Z"
          stroke="currentColor"
          strokeLinecap="round"
          strokeLinejoin="round"
          strokeWidth="1.7"
        />
        <path
          d="M9.5 14.5h5M12 12v5"
          stroke="currentColor"
          strokeLinecap="round"
          strokeWidth="1.7"
        />
      </Icon>
    ),
  },
  {
    title: "Кардиология",
    text: "Комплексное обследование сердца и сосудов на точном оборудовании.",
    color: "bg-[#fde9e4]",
    icon: (
      <Icon size={28}>
        <path
          d="M12 21s-7-4.4-7-10a4 4 0 0 1 7-2.5A4 4 0 0 1 19 11c0 5.6-7 10-7 10Z"
          stroke="currentColor"
          strokeWidth="1.7"
        />
        <path
          d="m8 12 2 0 1-2 2 5 1-3h2"
          stroke="currentColor"
          strokeLinecap="round"
          strokeLinejoin="round"
          strokeWidth="1.7"
        />
      </Icon>
    ),
  },
  {
    title: "Неврология",
    text: "Помогаем вернуть хорошее самочувствие, сон и ясность мышления.",
    color: "bg-[#eeeaf9]",
    icon: (
      <Icon size={28}>
        <path
          d="M9.5 5.2A3 3 0 0 0 5 7.8a3 3 0 0 0 .7 5.8A3 3 0 0 0 9 18.8M14.5 5.2A3 3 0 0 1 19 7.8a3 3 0 0 1-.7 5.8 3 3 0 0 1-3.3 5.2M12 4v16M9 9.5c1 0 1.5.4 3 1.5m3-1.5c-1 0-1.5.4-3 1.5M9 15c1 0 1.5-.4 3-1.5m3 1.5c-1 0-1.5-.4-3-1.5"
          stroke="currentColor"
          strokeLinecap="round"
          strokeLinejoin="round"
          strokeWidth="1.6"
        />
      </Icon>
    ),
  },
];

const doctors = [
  {
    name: "Анна Власова",
    role: "Терапевт, семейный врач",
    experience: "12 лет опыта",
    image:
      "https://images.unsplash.com/photo-1659353888906-adb3e0041693?crop=entropy&cs=tinysrgb&fit=crop&fm=jpg&q=85&w=700",
  },
  {
    name: "Михаил Соколов",
    role: "Кардиолог",
    experience: "15 лет опыта",
    image:
      "https://images.unsplash.com/photo-1612349317150-e413f6a5b16d?auto=format&fit=crop&q=85&w=700",
  },
  {
    name: "Елена Миронова",
    role: "Педиатр",
    experience: "9 лет опыта",
    image:
      "https://images.unsplash.com/photo-1594824476967-48c8b964273f?auto=format&fit=crop&q=85&w=700",
  },
];

function BookingModal({ onClose }: { onClose: () => void }) {
  const [sent, setSent] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setLoading(true);
    setError("");
    try {
      const res = await fetch("/api/appointments", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name: form.get("name"),
          phone: form.get("phone"),
          specialty: form.get("specialty") || null,
        }),
      });
      if (!res.ok) {
        const body = await res.json().catch(() => null);
        const detail = body?.detail;
        if (res.status >= 502) throw new TypeError("unavailable");
        throw new Error(
          res.status === 422
            ? "Проверьте номер: +996 XXX XX-XX-XX"
            : typeof detail === "string"
              ? detail
              : "Не удалось отправить заявку",
        );
      }
      setSent(true);
    } catch (e) {
      setError(
        e instanceof TypeError
          ? "Сервер недоступен. Позвоните нам: +996 (312) 12-34-56"
          : (e as Error).message,
      );
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    const handler = (event: KeyboardEvent) => event.key === "Escape" && onClose();
    document.addEventListener("keydown", handler);
    document.body.style.overflow = "hidden";
    return () => {
      document.removeEventListener("keydown", handler);
      document.body.style.overflow = "";
    };
  }, [onClose]);

  return (
    <div className="modal-backdrop" onMouseDown={onClose}>
      <div
        aria-labelledby="booking-title"
        aria-modal="true"
        className="modal-card"
        onMouseDown={(event) => event.stopPropagation()}
        role="dialog"
      >
        <button aria-label="Закрыть" className="modal-close" onClick={onClose}>
          <Icon size={20}>
            <path
              d="m6 6 12 12M18 6 6 18"
              stroke="currentColor"
              strokeLinecap="round"
              strokeWidth="1.8"
            />
          </Icon>
        </button>
        {sent ? (
          <div className="py-8 text-center">
            <div className="success-mark">
              <Icon size={32}>
                <path
                  d="m6 12 4 4 8-9"
                  stroke="currentColor"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  strokeWidth="2"
                />
              </Icon>
            </div>
            <h2 className="mt-5 text-2xl font-semibold text-[#183d37]">Заявка принята</h2>
            <p className="mx-auto mt-3 max-w-sm text-[#61716e]">
              Администратор клиники свяжется с вами в течение 10 минут и подберёт удобное время.
            </p>
            <button className="primary-button mt-7" onClick={onClose}>
              Хорошо
            </button>
          </div>
        ) : (
          <>
            <span className="eyebrow">Онлайн-запись</span>
            <h2
              id="booking-title"
              className="mt-3 text-3xl font-semibold tracking-[-0.04em] text-[#183d37]"
            >
              Записаться на приём
            </h2>
            <p className="mt-3 text-[#61716e]">
              Оставьте контакты — мы перезвоним и подберём врача.
            </p>
            <form className="mt-7 space-y-4" onSubmit={submit}>
              <label className="field-label">
                Ваше имя
                <input className="field" name="name" minLength={2} placeholder="Как к вам обращаться?" required />
              </label>
              <label className="field-label">
                Телефон
                <input
                  className="field"
                  inputMode="tel"
                  name="phone"
                  placeholder="+996 (___) __-__-__"
                  required
                />
              </label>
              <label className="field-label">
                Направление
                <select className="field" defaultValue="" name="specialty">
                  <option disabled value="">
                    Выберите направление
                  </option>
                  <option>Терапия</option>
                  <option>Педиатрия</option>
                  <option>Кардиология</option>
                  <option>Неврология</option>
                </select>
              </label>
              {error && (
                <p className="text-sm text-[#b3412f]" role="alert">
                  {error}
                </p>
              )}
              <button
                className="primary-button w-full justify-center"
                disabled={loading}
                type="submit"
              >
                {loading ? "Отправляем..." : "Отправить заявку"}
              </button>
              <p className="text-center text-xs leading-relaxed text-[#8b9997]">
                Нажимая кнопку, вы соглашаетесь на обработку персональных данных
              </p>
            </form>
          </>
        )}
      </div>
    </div>
  );
}

export default function App() {
  const [menuOpen, setMenuOpen] = useState(false);
  const [bookingOpen, setBookingOpen] = useState(false);
  const [faqOpen, setFaqOpen] = useState(0);

  const book = () => {
    setMenuOpen(false);
    setBookingOpen(true);
  };

  return (
    <div className="min-h-screen overflow-hidden bg-[#f8faf8] text-[#1d3935]">
      <header className="fixed inset-x-0 top-0 z-40 border-b border-[#dfe8e4]/80 bg-[#f8faf8]/90 backdrop-blur-xl">
        <div className="container-shell flex h-20 items-center justify-between">
          <a className="flex items-center gap-3" href="#top" aria-label="Клиника Баланс">
            <span className="logo-mark">
              <Icon size={23}>
                <path
                  d="M12 5v14M5 12h14"
                  stroke="currentColor"
                  strokeLinecap="round"
                  strokeWidth="2.4"
                />
              </Icon>
            </span>
            <span>
              <span className="block text-lg font-bold leading-none tracking-[-0.04em]">
                Баланс
              </span>
              <span className="mt-1 block text-[10px] font-medium uppercase tracking-[0.2em] text-[#82908e]">
                семейная клиника
              </span>
            </span>
          </a>
          <nav className="hidden items-center gap-8 lg:flex">
            <a className="nav-link" href="#services">
              Направления
            </a>
            <a className="nav-link" href="#doctors">
              Врачи
            </a>
            <a className="nav-link" href="#about">
              О клинике
            </a>
            <a className="nav-link" href="#reviews">
              Отзывы
            </a>
            <a className="nav-link" href="#contacts">
              Контакты
            </a>
          </nav>
          <div className="hidden items-center gap-5 md:flex">
            <a className="text-right" href="tel:+996312123456">
              <span className="block text-sm font-bold">+996 (312) 12-34-56</span>
              <span className="block text-[11px] text-[#7d8b89]">ежедневно, 8:00–21:00</span>
            </a>
            <button className="primary-button compact" onClick={book}>
              Записаться
            </button>
          </div>
          <button
            aria-label="Открыть меню"
            className="menu-button md:hidden"
            onClick={() => setMenuOpen(!menuOpen)}
          >
            <Icon>
              {menuOpen ? (
                <path
                  d="m6 6 12 12M18 6 6 18"
                  stroke="currentColor"
                  strokeLinecap="round"
                  strokeWidth="1.8"
                />
              ) : (
                <path
                  d="M4 7h16M4 12h16M4 17h16"
                  stroke="currentColor"
                  strokeLinecap="round"
                  strokeWidth="1.8"
                />
              )}
            </Icon>
          </button>
        </div>
        {menuOpen && (
          <div className="border-t border-[#dfe8e4] bg-[#f8faf8] px-5 py-5 md:hidden">
            <nav className="flex flex-col gap-1">
              {[
                ["Направления", "services"],
                ["Врачи", "doctors"],
                ["О клинике", "about"],
                ["Отзывы", "reviews"],
                ["Контакты", "contacts"],
              ].map(([label, id]) => (
                <a
                  key={id}
                  className="rounded-xl px-3 py-3 font-medium hover:bg-white"
                  href={`#${id}`}
                  onClick={() => setMenuOpen(false)}
                >
                  {label}
                </a>
              ))}
              <button className="primary-button mt-3 justify-center" onClick={book}>
                Записаться на приём
              </button>
            </nav>
          </div>
        )}
      </header>

      <main id="top">
        <section className="hero-section">
          <div className="container-shell grid items-center gap-12 pb-16 pt-32 lg:min-h-[790px] lg:grid-cols-[1.02fr_.98fr] lg:gap-16 lg:pb-20 lg:pt-28">
            <div className="relative z-10">
              <div className="inline-flex items-center gap-2 rounded-full border border-[#cde3da] bg-white/80 px-4 py-2 text-xs font-semibold text-[#3b7568]">
                <span className="h-2 w-2 rounded-full bg-[#67b69f] shadow-[0_0_0_4px_#dff3eb]" />
                Принимаем сегодня до 21:00
              </div>
              <h1 className="hero-title mt-7">
                Медицина,
                <br />
                которая <em>слышит</em>
              </h1>
              <p className="mt-7 max-w-xl text-lg leading-relaxed text-[#5f716e]">
                Семейная клиника доказательной медицины. Бережно разбираемся в причинах, объясняем
                простыми словами и остаёмся рядом.
              </p>
              <div className="mt-9 flex flex-col gap-3 sm:flex-row">
                <button className="primary-button justify-center" onClick={book}>
                  Записаться на приём
                  <Icon size={18}>
                    <path
                      d="M5 12h14m-5-5 5 5-5 5"
                      stroke="currentColor"
                      strokeLinecap="round"
                      strokeLinejoin="round"
                      strokeWidth="1.8"
                    />
                  </Icon>
                </button>
                <a className="secondary-button justify-center" href="#services">
                  Выбрать специалиста
                </a>
              </div>
              <div className="mt-11 flex flex-wrap gap-x-8 gap-y-4 text-sm font-medium text-[#526662]">
                {["Без лишних назначений", "Приём точно по времени", "Врачи с опытом от 7 лет"].map(
                  (item) => (
                    <span className="flex items-center gap-2" key={item}>
                      <span className="flex h-5 w-5 items-center justify-center rounded-full bg-[#dcefe8] text-[#397766]">
                        <Icon size={12}>
                          <path
                            d="m3 6 2 2 4-5"
                            stroke="currentColor"
                            strokeLinecap="round"
                            strokeLinejoin="round"
                            strokeWidth="1.8"
                          />
                        </Icon>
                      </span>
                      {item}
                    </span>
                  ),
                )}
              </div>
            </div>
            <div className="hero-visual">
              <div className="hero-image-wrap">
                <img src={doctorImage} alt="Врач семейной клиники Баланс" />
              </div>
              <div className="floating-card rating-card">
                <div className="flex -space-x-2">
                  {doctors.map((doctor) => (
                    <img
                      alt=""
                      className="h-9 w-9 rounded-full border-2 border-white object-cover"
                      key={doctor.name}
                      src={doctor.image}
                    />
                  ))}
                </div>
                <div>
                  <div className="font-bold text-[#24443f]">
                    4,9 <span className="text-[#e8aa3e]">★★★★★</span>
                  </div>
                  <div className="text-[11px] text-[#7b8a87]">более 1 200 отзывов</div>
                </div>
              </div>
              <div className="floating-card schedule-card">
                <span className="flex h-10 w-10 items-center justify-center rounded-full bg-[#e5f3ed] text-[#3f806f]">
                  <Icon size={20}>
                    <path
                      d="M7 3v3m10-3v3M4 9h16M5 5h14a1 1 0 0 1 1 1v14H4V6a1 1 0 0 1 1-1Z"
                      stroke="currentColor"
                      strokeLinecap="round"
                      strokeLinejoin="round"
                      strokeWidth="1.6"
                    />
                  </Icon>
                </span>
                <div>
                  <div className="text-xs text-[#7b8a87]">Ближайшее окно</div>
                  <div className="text-sm font-bold">Сегодня, 16:30</div>
                </div>
              </div>
            </div>
          </div>
        </section>

        <section className="section-pad" id="services">
          <div className="container-shell">
            <div className="section-heading">
              <div>
                <span className="eyebrow">Направления</span>
                <h2 className="section-title">
                  Всё необходимое
                  <br />
                  для здоровья семьи
                </h2>
              </div>
              <p className="section-copy">
                Принимаем взрослых и детей. В одном месте можно пройти консультацию, диагностику и
                лечение.
              </p>
            </div>
            <div className="mt-12 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              {services.map((service, index) => (
                <article className="service-card" key={service.title}>
                  <div className={`service-icon ${service.color}`}>{service.icon}</div>
                  <h3 className="mt-7 text-xl font-semibold tracking-[-0.03em]">{service.title}</h3>
                  <p className="mt-3 text-sm leading-relaxed text-[#70807d]">{service.text}</p>
                  <button
                    className="mt-7 flex items-center gap-2 text-sm font-bold text-[#357565]"
                    onClick={book}
                  >
                    Записаться{" "}
                    <Icon size={16}>
                      <path
                        d="M5 12h14m-5-5 5 5-5 5"
                        stroke="currentColor"
                        strokeLinecap="round"
                        strokeLinejoin="round"
                        strokeWidth="1.8"
                      />
                    </Icon>
                  </button>
                  <span className="card-index">0{index + 1}</span>
                </article>
              ))}
            </div>
            <div className="mt-8 text-center">
              <button className="text-link" onClick={book}>
                Смотреть все 18 направлений <span>↗</span>
              </button>
            </div>
          </div>
        </section>

        <section className="section-pad bg-[#173f38] text-white" id="about">
          <div className="container-shell grid items-center gap-14 lg:grid-cols-2 lg:gap-24">
            <div className="about-collage">
              <img
                alt="Современный интерьер клиники"
                className="about-main-img"
                src="https://images.unsplash.com/photo-1519494026892-80bbd2d6fd0d?auto=format&fit=crop&q=85&w=1000"
              />
              <div className="about-badge">
                <strong>8 лет</strong>
                <span>
                  заботимся
                  <br />о семьях
                </span>
              </div>
            </div>
            <div>
              <span className="eyebrow light">О клинике</span>
              <h2 className="section-title mt-5 text-white">
                Не лечим анализы.
                <br />
                Лечим человека.
              </h2>
              <p className="mt-6 text-lg leading-relaxed text-[#b9cec8]">
                Мы создали пространство, где можно не торопиться, задавать вопросы и понимать, что
                происходит с вашим здоровьем.
              </p>
              <div className="mt-10 grid grid-cols-2 gap-x-8 gap-y-8">
                {[
                  ["25+", "опытных врачей"],
                  ["18", "направлений"],
                  ["12 000+", "пациентов в год"],
                  ["40 мин", "на первичный приём"],
                ].map(([value, label]) => (
                  <div className="border-t border-white/20 pt-5" key={label}>
                    <strong className="text-3xl font-semibold tracking-[-0.04em]">{value}</strong>
                    <span className="mt-1 block text-sm text-[#a9c2bc]">{label}</span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </section>

        <section className="section-pad" id="doctors">
          <div className="container-shell">
            <div className="section-heading">
              <div>
                <span className="eyebrow">Наши специалисты</span>
                <h2 className="section-title">
                  Врачи, которым
                  <br />
                  можно доверять
                </h2>
              </div>
              <p className="section-copy">
                Наши врачи регулярно повышают квалификацию и придерживаются принципов доказательной
                медицины.
              </p>
            </div>
            <div className="mt-12 grid gap-5 md:grid-cols-3">
              {doctors.map((doctor) => (
                <article className="doctor-card group" key={doctor.name}>
                  <div className="doctor-image">
                    <img alt={`${doctor.name}, ${doctor.role}`} src={doctor.image} />
                  </div>
                  <div className="flex items-end justify-between gap-4 p-6">
                    <div>
                      <p className="text-xs font-semibold uppercase tracking-[.12em] text-[#579080]">
                        {doctor.role}
                      </p>
                      <h3 className="mt-2 text-xl font-semibold">{doctor.name}</h3>
                      <p className="mt-1 text-sm text-[#778683]">{doctor.experience}</p>
                    </div>
                    <button
                      aria-label={`Записаться к врачу ${doctor.name}`}
                      className="round-arrow"
                      onClick={book}
                    >
                      <Icon size={18}>
                        <path
                          d="M5 12h14m-5-5 5 5-5 5"
                          stroke="currentColor"
                          strokeLinecap="round"
                          strokeLinejoin="round"
                          strokeWidth="1.8"
                        />
                      </Icon>
                    </button>
                  </div>
                </article>
              ))}
            </div>
          </div>
        </section>

        <section className="section-pad bg-[#eef4f1]" id="reviews">
          <div className="container-shell">
            <div className="mx-auto max-w-3xl text-center">
              <span className="eyebrow">Отзывы пациентов</span>
              <div className="mt-8 text-2xl tracking-[.15em] text-[#e5a63a]">★★★★★</div>
              <blockquote className="review-quote">
                «Впервые врач не просто выписал назначения, а подробно объяснил, что со мной
                происходит. Ушла с приёма спокойно и с понятным планом действий.»
              </blockquote>
              <div className="mt-7">
                <strong className="text-sm">Мария, пациент клиники</strong>
                <span className="mt-1 block text-xs text-[#7c8b88]">
                  Приём у терапевта Анны Власовой
                </span>
              </div>
              <div className="mt-8 flex justify-center gap-2">
                <span className="h-2 w-7 rounded-full bg-[#4b8b79]" />
                <span className="h-2 w-2 rounded-full bg-[#c4d3cf]" />
                <span className="h-2 w-2 rounded-full bg-[#c4d3cf]" />
              </div>
            </div>
          </div>
        </section>

        <section className="section-pad">
          <div className="container-shell grid gap-12 lg:grid-cols-[.8fr_1.2fr] lg:gap-24">
            <div>
              <span className="eyebrow">Частые вопросы</span>
              <h2 className="section-title mt-5">
                Всё, что важно
                <br />
                знать до приёма
              </h2>
              <p className="section-copy mt-5">
                Не нашли ответ? Позвоните нам — администратор всё подскажет.
              </p>
            </div>
            <div>
              {[
                [
                  "Что взять с собой на первый приём?",
                  "Паспорт, полис (если есть) и результаты недавних исследований. Если документов нет — не переживайте, врач всё равно сможет провести консультацию.",
                ],
                [
                  "Можно ли записаться на сегодня?",
                  "Да, обычно у нас есть несколько свободных окон в течение дня. Оставьте заявку или позвоните администратору.",
                ],
                [
                  "Как проходит онлайн-консультация?",
                  "В назначенное время врач свяжется с вами по защищённой видеосвязи, изучит жалобы и документы, даст рекомендации.",
                ],
                [
                  "Вы принимаете детей?",
                  "Да, в клинике работают опытные педиатры и детские специалисты. Мы принимаем детей с первых дней жизни.",
                ],
              ].map(([question, answer], index) => (
                <div className="faq-item" key={question}>
                  <button
                    aria-expanded={faqOpen === index}
                    className="faq-button"
                    onClick={() => setFaqOpen(faqOpen === index ? -1 : index)}
                  >
                    <span>{question}</span>
                    <span className={`faq-plus ${faqOpen === index ? "rotate-45" : ""}`}>+</span>
                  </button>
                  {faqOpen === index && (
                    <p className="pb-6 pr-12 text-sm leading-relaxed text-[#687a77]">{answer}</p>
                  )}
                </div>
              ))}
            </div>
          </div>
        </section>

        <section className="pb-20" id="contacts">
          <div className="container-shell">
            <div className="contact-banner">
              <div className="relative z-10 max-w-xl">
                <span className="eyebrow light">Мы рядом</span>
                <h2 className="mt-5 text-4xl font-semibold tracking-[-0.05em] text-white sm:text-5xl">
                  Начните заботиться
                  <br />о себе сегодня
                </h2>
                <p className="mt-5 max-w-md text-[#c5d9d4]">
                  Подберём врача и удобное время. Ответим на вопросы и напомним о приёме.
                </p>
                <button className="light-button mt-8" onClick={book}>
                  Записаться на приём <span>→</span>
                </button>
              </div>
              <div className="contact-details">
                <div>
                  <span>Телефон</span>
                  <a href="tel:+996312123456">+996 (312) 12-34-56</a>
                </div>
                <div>
                  <span>Адрес</span>
                  <strong>Бишкек, пр. Чуй, 12</strong>
                </div>
                <div>
                  <span>Режим работы</span>
                  <strong>Ежедневно, 8:00–21:00</strong>
                </div>
              </div>
            </div>
          </div>
        </section>
      </main>

      <footer className="border-t border-[#dce6e2] py-8">
        <div className="container-shell flex flex-col gap-5 text-sm text-[#788784] md:flex-row md:items-center md:justify-between">
          <div className="flex items-center gap-2 font-semibold text-[#24443f]">
            <span className="logo-mark small">+</span> Баланс
          </div>
          <p>© 2025 Семейная клиника «Баланс»</p>
          <div className="flex gap-6">
            <a href="#top">Лицензии</a>
            <a href="#top">Политика конфиденциальности</a>
          </div>
        </div>
      </footer>
      {bookingOpen && <BookingModal onClose={() => setBookingOpen(false)} />}
    </div>
  );
}
