type ProfileProps = {
    email: string
}

function Profile({ email }: ProfileProps) {
    return (
        <section className="profile-page">
            <h2>Мой профиль</h2>
            <p>Информация о моем аккаунте</p>

            <h3>Электронная почта</h3>
            <p>{email}</p>
        </section>
    )
}

export default Profile