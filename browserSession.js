// Milestone 2

function showLoggedInUI() {
	const isLoggedIn = sessionStorage.getItem("first_name");
	if (isLoggedIn) {
		var welcomeMessage = document.getElementById("welcomeMessage");
		welcomeMessage.textContent = "Welcome, " + firstName + "!";
		welcomeMessage.hidden = false;
		document.getElementById("logoutBtn").hidden = false;
		// TODO: hide the register and login page links on the nav bar- ISMAT
	} else {
		welcomeMessage.hidden = true;
		document.getElementById("logoutBtn").hidden = true;
	}
}

function register() {
	// Can redirect if we want to later
	//window.location.href = "LoginPage.html";
}

function logIn(firstName) {
	sessionStorage.setItem("first_name", firstName);
        window.location.href = "it340HomePage.html";
}

function logOut() {
	sessionStorage.clear();
	window.location.href = "LoginPage.html";
}
