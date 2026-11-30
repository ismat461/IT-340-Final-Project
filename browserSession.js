// Milestone 2

const isLoggedIn = sessionStorage.getItem("first_name");

if (isLoggedIn) {
	var welcomeMessage = document.getElementById("welcomeMessage");
	welcomeMessage.textContent = "Welcome, " + firstName + "!";
	welcomeMessage.hidden = false;
	document.getElementById("logoutBtn").hidden = false;
	// TODO: hide the register and login page links on the nav bar- ISMAT
}

function logIn() {




}



function logOut() {
	sessionStorage.clear();
	document.getElementById("logoutBtn").hidden = true;
	window.location.href = "LoginPage.html";
}
