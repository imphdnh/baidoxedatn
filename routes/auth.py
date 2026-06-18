"""
routes/auth.py
==============
Xác thực người dùng: đăng nhập, đăng xuất,
và middleware kiểm tra session trước mỗi request.
"""

from flask import Blueprint, render_template, request, redirect, session

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")

        # Tài khoản mặc định (có thể chuyển sang DB sau)
        if username == "admin" and password == "123":
            session["user"] = username
            return redirect("/")

        return render_template("login.html", error="Sai tài khoản hoặc mật khẩu!")

    return render_template("login.html")


@auth_bp.route("/logout")
def logout():
    session.clear()
    return redirect("/login")
